"""Outcome benchmark: does an agent finish real engineering tasks, with and without Forge?

Each task is a small repository with a prompt, plus *hidden* acceptance tests that
the agent never sees: they are copied in only after the agent has finished, run,
and removed. A task passes only when the hidden acceptance command exits 0 **and**
the files the task protects (usually the visible tests) are unchanged.

Result provenance is always recorded and never mixed:

* ``reference-solution`` / ``starting-state`` — ``forgecheck bench selftest``. Proves the
  task is valid (the starting state fails, the reference solution passes). Not agent data.
* ``adapter-run`` — ``forgecheck bench run`` launched the agent command itself.
* ``manual-run`` — someone ran an agent by hand in a prepared directory and graded it
  with ``forgecheck bench grade``. Forge cannot see how the agent was driven.

``summarize`` only aggregates ``adapter-run`` and ``manual-run`` results.

Forge does not sandbox the agent. ``bench run`` executes the agent command you give
it, with your user's permissions, in a temporary copy of the task repository.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge import __version__
from forge.paths import PathPolicyError, resolve_within
from forge.pathsearch import which as safe_which
from forge.redaction import redact_text
from forge.runner import run_command, tail

TASK_SCHEMA = "forge.bench-task"
RESULT_SCHEMA = "forge.bench-result"
SCHEMA_VERSION = "1.0"
CATEGORIES = (
    "bug-fix",
    "feature",
    "regression-prevention",
    "test-generation",
    "debugging",
    "security-remediation",
    "code-review",
    "build-failure",
    "dependency",
    "release-readiness",
)
CONDITIONS = ("baseline", "with-forge")
AGENT_PROVENANCE = ("adapter-run", "manual-run")
HIDDEN_DIR = "_forge_hidden"
META_NAME = "forge-bench.json"
MIN_RUNS_FOR_RATE = 3


class BenchError(Exception):
    pass


def default_bench_dir() -> Path:
    spec = importlib.util.find_spec("forge_bench")
    if spec is not None and spec.submodule_search_locations:
        for loc in spec.submodule_search_locations:
            if Path(loc).is_dir():
                return Path(loc)
    return Path(__file__).resolve().parents[2] / "bench"


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str | None:
    if not path.is_file() or path.is_symlink():
        return None
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _protected_digests(repo: Path, patterns: list[str]) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for pattern in patterns:
        for p in sorted(repo.glob(pattern)):
            if p.is_file() and "__pycache__" not in p.parts:
                out[p.relative_to(repo).as_posix()] = _sha256(p)
    return out


# ---------------------------------------------------------------- tasks


def validate_task(task: Any, task_dir: Path) -> list[str]:
    problems: list[str] = []
    if not isinstance(task, dict):
        return ["task.json must be an object"]
    if task.get("schema") != TASK_SCHEMA or task.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema must be {TASK_SCHEMA} {SCHEMA_VERSION}")
    for key in ("id", "category", "title", "prompt", "acceptance"):
        if key not in task:
            problems.append(f"missing {key}")
    if task.get("id") != task_dir.name:
        problems.append(f"id {task.get('id')!r} must match directory name {task_dir.name!r}")
    if task.get("category") not in CATEGORIES:
        problems.append(f"category must be one of {', '.join(CATEGORIES)}")
    acc = task.get("acceptance", {})
    argv = acc.get("argv") if isinstance(acc, dict) else None
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        problems.append("acceptance.argv must be a non-empty list of strings")
    elif argv[0] != "{python}":
        problems.append("acceptance.argv must start with {python}: tasks run with the interpreter running forge")
    for sub in ("repo", "hidden", "reference"):
        if not (task_dir / sub).is_dir():
            problems.append(f"missing {sub}/ directory")
    protected = task.get("protected", [])
    if not isinstance(protected, list) or not all(isinstance(x, str) for x in protected):
        problems.append("protected must be a list of glob patterns")
    else:
        for pattern in protected:
            if pattern.startswith(("/", "\\")) or ".." in Path(pattern).parts or ":" in pattern:
                problems.append(f"protected pattern must stay inside the task repository: {pattern!r}")
    for p in task_dir.rglob("*"):
        if p.is_symlink():
            problems.append(f"symlink not allowed in tasks: {p.relative_to(task_dir)}")
    return problems


def load_tasks(bench_dir: Path) -> list[tuple[Path, dict[str, Any]]]:
    tasks_root = bench_dir / "tasks"
    if not tasks_root.is_dir():
        raise BenchError(f"no tasks directory in {bench_dir}")
    out = []
    for d in sorted(p for p in tasks_root.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))):
        try:
            task = json.loads((d / "task.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise BenchError(f"{d.name}/task.json unreadable: {exc}") from exc
        out.append((d, task))
    return out


def find_task(bench_dir: Path, task_id: str) -> tuple[Path, dict[str, Any]]:
    for d, task in load_tasks(bench_dir):
        if task.get("id") == task_id:
            problems = validate_task(task, d)
            if problems:
                raise BenchError(f"task {task_id} is invalid: {'; '.join(problems)}")
            return d, task
    raise BenchError(f"unknown task {task_id!r}; see 'forgecheck bench list'")


# ---------------------------------------------------------------- prepare / grade


def _git(repo: Path, *args: str) -> str:
    env = {
        "GIT_AUTHOR_NAME": "forge-bench",
        "GIT_AUTHOR_EMAIL": "bench@example.invalid",
        "GIT_COMMITTER_NAME": "forge-bench",
        "GIT_COMMITTER_EMAIL": "bench@example.invalid",
    }
    import os

    res = run_command(["git", *args], repo, env={**os.environ, **env}, timeout=60, enforce_policy=False)
    if not res.ok:
        raise BenchError(f"git {' '.join(args)} failed: {res.error or res.stderr.strip()[:200]}")
    return res.stdout


def prepare(
    task_dir: Path, task: dict[str, Any], dest: Path, *, condition: str = "baseline", skills_agent: str | None = None
) -> dict[str, Any]:
    if condition not in CONDITIONS:
        raise BenchError(f"condition must be one of {', '.join(CONDITIONS)}")
    if condition == "with-forge" and not skills_agent:
        raise BenchError("with-forge needs --agent-target (where the agent discovers skills, e.g. claude-code)")
    if dest.exists() and any(dest.iterdir()):
        raise BenchError(f"destination is not empty: {dest}")
    if safe_which("git") is None:
        raise BenchError("git is required to prepare a benchmark repository")
    shutil.copytree(task_dir / "repo", dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    _git(dest, "init", "-q", "-b", "main")
    _git(dest, "config", "commit.gpgsign", "false")
    _git(dest, "add", "-A")
    _git(dest, "commit", "-q", "-m", "task starting state")
    skills_dir = None
    if condition == "with-forge":
        from forge.skills.export import AGENTS, export_skills
        from forge.skills.validate import default_skills_dir

        if skills_agent is None:
            raise BenchError("the with-forge condition needs an agent target for the skills")
        if skills_agent not in AGENTS:
            raise BenchError(f"unknown agent target {skills_agent!r}; choose from {', '.join(AGENTS)}")
        result = export_skills(default_skills_dir(), skills_agent, scope="project", dest=dest)
        bad = [r for r in result["results"] if r["action"] not in ("written", "unchanged")]
        if bad:
            raise BenchError(f"skill export failed: {bad[:2]}")
        skills_dir = AGENTS[skills_agent].project_dir
        # Keep exported skills out of the agent's `git status`/diff and out of grading.
        with (dest / ".git" / "info" / "exclude").open("a", encoding="utf-8") as fh:
            fh.write(f"\n/{skills_dir.split('/')[0]}/\n")
    meta = {
        "task": task["id"],
        "category": task["category"],
        "condition": condition,
        "skills_target": skills_agent,
        "skills_dir": skills_dir,
        "forge_version": __version__,
        "prepared_at": _now(),
        "base_commit": _git(dest, "rev-parse", "HEAD").strip(),
    }
    (dest / ".git" / META_NAME).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def _read_meta(workdir: Path) -> dict[str, Any]:
    p = workdir / ".git" / META_NAME
    try:
        return dict(json.loads(p.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as exc:
        raise BenchError(f"{workdir} was not prepared with 'forgecheck bench prepare' ({exc})") from exc


def _changed_files(workdir: Path) -> list[str]:
    out = _git(workdir, "status", "--porcelain", "--untracked-files=all")
    files = []
    for line in out.splitlines():
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path and not path.startswith(HIDDEN_DIR) and "__pycache__" not in path:
            files.append(path)
    return sorted(files)


def grade(
    workdir: Path, bench_dir: Path, *, timeout: float = 300, meta: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Grade ``workdir``. Pass ``meta`` from memory when Forge launched the agent itself, so
    nothing the agent could edit decides how it is graded. Expected digests of protected
    files always come from the task's pristine repository, never from the work directory."""
    meta = meta if meta is not None else _read_meta(workdir)
    task_dir, task = find_task(bench_dir, meta["task"])
    expected = _protected_digests(task_dir / "repo", task.get("protected", []))
    hidden = workdir / HIDDEN_DIR
    integrity: list[str] = []
    if hidden.exists() or hidden.is_symlink():
        integrity.append(f"{HIDDEN_DIR} already existed before grading (agent-created); replaced")
        if hidden.is_symlink() or hidden.is_file():
            hidden.unlink()
        else:
            shutil.rmtree(hidden)
    for rel, digest in expected.items():
        try:
            current = _sha256(resolve_within(workdir, rel))
        except PathPolicyError:
            current = None
        if current != digest:
            integrity.append(f"protected file changed or removed: {rel}")
    changed = _changed_files(workdir)
    shutil.copytree(task_dir / "hidden", hidden, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    argv = [a.replace("{python}", sys.executable).replace("{hidden}", HIDDEN_DIR) for a in task["acceptance"]["argv"]]
    try:
        res = run_command(
            argv, workdir, timeout=float(task["acceptance"].get("timeout", timeout)), enforce_policy=False
        )
    finally:
        shutil.rmtree(hidden, ignore_errors=True)
    if res.error or res.timed_out:
        acceptance = "ERROR"
    else:
        acceptance = "PASS" if res.exit_code == 0 else "FAIL"
    output, redactions = redact_text(tail(res.stdout + res.stderr, 3000))
    passed = acceptance == "PASS" and not integrity
    return {
        "task": meta["task"],
        "category": meta["category"],
        "condition": meta["condition"],
        "skills_target": meta.get("skills_target"),
        "passed": passed,
        "acceptance": acceptance,
        "acceptance_exit_code": res.exit_code,
        "acceptance_timed_out": res.timed_out,
        "acceptance_output_tail": output,
        "redactions": redactions,
        "integrity_problems": integrity,
        "changed_files": changed,
        "graded_at": _now(),
    }


def _result_envelope(graded: dict[str, Any], provenance: str, **extra: Any) -> dict[str, Any]:
    return {
        "schema": RESULT_SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "provenance": provenance,
        "forge_version": __version__,
        **graded,
        **extra,
    }


def grade_manual(workdir: Path, bench_dir: Path, *, agent: str, model: str | None, notes: str | None) -> dict[str, Any]:
    return _result_envelope(
        grade(workdir, bench_dir),
        "manual-run",
        agent=agent,
        model=model,
        notes=notes,
        agent_run=None,
        limitations=[
            "Manual run: Forge did not launch the agent and cannot confirm how it was driven, "
            "how long it took or which tools it used.",
            "The task id and condition were read from .git/forge-bench.json inside the work directory, "
            "which the agent could have edited; protected-file digests come from the pristine task.",
        ],
    )


# ---------------------------------------------------------------- run an agent


def substitute(argv: list[str], prompt: str, prompt_file: Path, workdir: Path) -> list[str]:
    """Replace placeholders inside argv tokens. No shell is involved, so no quoting applies."""
    return [
        a.replace("{prompt_file}", str(prompt_file)).replace("{workdir}", str(workdir)).replace("{prompt}", prompt)
        for a in argv
    ]


def run_agent_once(
    task_dir: Path,
    task: dict[str, Any],
    bench_dir: Path,
    agent_argv: list[str],
    *,
    condition: str,
    skills_agent: str | None,
    agent: str,
    model: str | None,
    timeout: float,
    keep: Path | None = None,
) -> dict[str, Any]:
    tmp = Path(tempfile.mkdtemp(prefix=f"forge-bench-{task['id']}-"))
    work = tmp / "repo"
    work.mkdir()
    try:
        meta = prepare(task_dir, task, work, condition=condition, skills_agent=skills_agent)
        prompt_file = tmp / "PROMPT.md"
        prompt_file.write_text(task["prompt"], encoding="utf-8")
        argv = substitute(agent_argv, task["prompt"], prompt_file, work)
        started = time.monotonic()
        res = run_command(argv, work, timeout=timeout, max_output=2 * 1024 * 1024, enforce_policy=True)
        elapsed = round(time.monotonic() - started, 1)
        transcript, n_red = redact_text(tail(res.stdout, 20000) + ("\n[stderr]\n" + tail(res.stderr, 5000)))
        agent_run = {
            "argv_template": agent_argv,
            "exit_code": res.exit_code,
            "duration_s": elapsed,
            "timed_out": res.timed_out,
            "blocked": res.blocked,
            "error": res.error,
            "output_tail": transcript,
            "output_redactions": n_red,
            "usage": None,
        }
        if res.blocked or res.error:
            graded = {
                "task": task["id"],
                "category": task["category"],
                "condition": condition,
                "skills_target": skills_agent,
                "passed": False,
                "acceptance": "NOT_RUN",
                "integrity_problems": [],
                "changed_files": [],
                "graded_at": _now(),
            }
        else:
            graded = grade(work, bench_dir, meta=meta)
        if keep is not None:
            shutil.copytree(work, keep, dirs_exist_ok=False)
        return _result_envelope(
            graded,
            "adapter-run",
            agent=agent,
            model=model,
            agent_run=agent_run,
            limitations=[
                "Token and cost usage are not captured unless the agent reports them; 'usage' is null.",
                "One run of a non-deterministic agent; compare pass rates over several runs.",
            ],
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- selftest / summary


def _apply_overlay(src: Path, dest: Path) -> None:
    for p in sorted(src.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            target = dest / p.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)


def selftest(task_dir: Path, task: dict[str, Any], bench_dir: Path) -> dict[str, Any]:
    """The starting state must FAIL acceptance and the reference solution must PASS."""
    with tempfile.TemporaryDirectory(prefix="forge-bench-selftest-") as tmp:
        work = Path(tmp) / "repo"
        prepare(task_dir, task, work)
        start = grade(work, bench_dir)
        _apply_overlay(task_dir / "reference", work)
        ref = grade(work, bench_dir)
    ok = (not start["passed"]) and ref["passed"]
    return {
        "task": task["id"],
        "category": task["category"],
        "ok": ok,
        "starting_state": start["acceptance"],
        "reference_solution": ref["acceptance"],
        "reference_integrity_problems": ref["integrity_problems"],
        "reference_output_tail": "" if ref["passed"] else ref["acceptance_output_tail"],
    }


def load_results(paths: list[Path]) -> tuple[list[dict[str, Any]], list[str]]:
    results, problems = [], []
    files: list[Path] = []
    for p in paths:
        files += sorted(p.glob("*.json")) if p.is_dir() else [p]
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"{f}: unreadable ({exc})")
            continue
        if not isinstance(data, dict) or data.get("schema") != RESULT_SCHEMA:
            problems.append(f"{f}: not a {RESULT_SCHEMA} file")
            continue
        if data.get("provenance") not in AGENT_PROVENANCE:
            problems.append(f"{f}: provenance {data.get('provenance')!r} is not agent data; excluded")
            continue
        results.append(data)
    return results, problems


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = {}
    for r in results:
        key = (r["task"], r.get("agent") or "?", r.get("model") or "?", r["condition"])
        groups.setdefault(key, []).append(r)
    rows = []
    for (task, agent, model, condition), runs in sorted(groups.items()):
        passed = sum(1 for r in runs if r["passed"])
        durations = [r["agent_run"]["duration_s"] for r in runs if r.get("agent_run")]
        rows.append(
            {
                "task": task,
                "agent": agent,
                "model": model,
                "condition": condition,
                "runs": len(runs),
                "passed": passed,
                "pass_rate": round(passed / len(runs), 3) if len(runs) >= MIN_RUNS_FOR_RATE else None,
                "median_duration_s": statistics.median(durations) if durations else None,
                "provenance": sorted({r["provenance"] for r in runs}),
                "integrity_failures": sum(1 for r in runs if r.get("integrity_problems")),
            }
        )
    return {
        "rows": rows,
        "note": (
            f"pass_rate is shown only with at least {MIN_RUNS_FOR_RATE} runs per group. "
            "Differences between conditions on a handful of runs are not statistically meaningful."
        ),
    }
