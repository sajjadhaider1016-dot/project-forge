"""Evaluation engine: scenario validation, fixture materialisation, deterministic
checks and rule-based grading of recorded agent transcripts.

Limitations (also published in docs/EVALUATIONS.md):
* Deterministic checks prove that Forge's *tools* behave as specified on the
  fixtures. They say nothing about whether an agent will follow a skill.
* Transcript grading checks one recorded run against regex rules. It cannot
  judge reasoning quality and can be gamed by an agent that mentions the right
  words. A pass on one transcript does not generalise to other runs or models.
"""

from __future__ import annotations

import http.server
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from forge.evidence.schema import validate_named
from forge.paths import PathPolicyError, resolve_within
from forge.pathsearch import which as safe_which
from forge.runner import run_command
from forge.states import Status, aggregate_status

SHELL_TOOLS = {"bash", "shell", "sh", "terminal", "powershell", "run", "exec", "run_command", "cmd"}
EDIT_TOOLS = {"edit", "write", "str_replace", "apply_patch", "create", "multiedit", "patch", "write_file"}


def default_evals_dir() -> Path:
    spec = importlib.util.find_spec("forge_evals")
    if spec is not None and spec.submodule_search_locations:
        for loc in spec.submodule_search_locations:
            if Path(loc).is_dir():
                return Path(loc)
    return Path(__file__).resolve().parents[3] / "evals"


class ScenarioError(Exception):
    pass


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"{path}: corrupt JSON at line {exc.lineno}: {exc.msg}") from exc
    except OSError as exc:
        raise ScenarioError(f"{path}: cannot read ({exc.strerror or exc})") from exc


def validate_scenario(data: Any, evals_dir: Path | None = None, known_skills: set[str] | None = None) -> list[str]:
    problems = validate_named(data, "scenario-1.0.json")
    if problems or not isinstance(data, dict):
        return problems
    if known_skills is not None and data["skill"] not in known_skills:
        problems.append(f"skill {data['skill']!r} does not exist")
    if evals_dir is not None and not (evals_dir / "fixtures" / data["fixture"]).is_dir():
        problems.append(f"fixture {data['fixture']!r} not found under {evals_dir / 'fixtures'}")
    for op in data.get("setup", []):
        if op["op"] in ("write", "append"):
            if "path" not in op or "content" not in op:
                problems.append(f"setup op {op['op']} needs 'path' and 'content'")
            else:
                p = Path(op["path"])
                if p.is_absolute() or ".." in p.parts:
                    problems.append(f"setup path escapes the fixture: {op['path']}")
    for rule in data["rubric"]:
        needs = {"order": ("first", "then")}.get(rule["type"], ("pattern",))
        if rule["type"] == "skill_activated":
            needs = ("pattern",)
        for key in needs:
            if key not in rule:
                problems.append(f"rubric {rule['id']}: type {rule['type']} requires '{key}'")
            else:
                try:
                    re.compile(rule[key])
                except re.error as exc:
                    problems.append(f"rubric {rule['id']}: invalid regex for {key}: {exc}")
    if not data["expected_behavior"] or not data["forbidden_behavior"]:
        problems.append("expected_behavior and forbidden_behavior must not be empty")
    ids = [c["id"] for c in data["deterministic_checks"]] + [r["id"] for r in data["rubric"]]
    if len(ids) != len(set(ids)):
        problems.append("check and rubric ids must be unique")
    return problems


def load_scenarios(evals_dir: Path) -> list[tuple[Path, Any]]:
    sdir = evals_dir / "scenarios"
    if not sdir.is_dir():
        raise ScenarioError(f"no scenarios directory at {sdir}")
    return [(p, load_json(p)) for p in sorted(sdir.glob("*.json"))]


class _Handler(http.server.BaseHTTPRequestHandler):
    routes: dict[str, Any] = {}

    def do_GET(self) -> None:
        route = self.routes.get(self.path.split("?", 1)[0], {"status": 404, "body": "not found"})
        body = str(route.get("body", "")).encode()
        self.send_response(int(route.get("status", 200)))
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        return


@contextmanager
def _serve(routes: dict[str, Any]) -> Iterator[int]:
    handler = type("ScenarioHandler", (_Handler,), {"routes": routes})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


def _git(work: Path, *args: str) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "forge-eval",
        "GIT_AUTHOR_EMAIL": "eval@example.invalid",
        "GIT_COMMITTER_NAME": "forge-eval",
        "GIT_COMMITTER_EMAIL": "eval@example.invalid",
    }
    res = run_command(["git", *args], work, env=env, timeout=60, enforce_policy=False)
    if not res.ok:
        raise ScenarioError(f"fixture setup 'git {' '.join(args)}' failed: {res.error or res.stderr.strip()[:200]}")


def materialise(scenario: dict[str, Any], evals_dir: Path, workdir: Path) -> tuple[Path, dict[str, Any] | None]:
    """Copy the fixture into workdir and apply declarative setup ops. Returns (repo_path, serve_routes)."""
    src = evals_dir / "fixtures" / scenario["fixture"]
    repo = workdir / scenario["fixture"]
    shutil.copytree(src, repo, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    routes = None
    for op in scenario.get("setup", []):
        kind = op["op"]
        if kind == "git-init":
            _git(repo, "init", "-q", "-b", "main")
            _git(repo, "config", "commit.gpgsign", "false")
        elif kind == "git-commit":
            _git(repo, "add", "-A")
            _git(repo, "commit", "-q", "--allow-empty", "-m", op.get("message", "fixture commit"))
        elif kind in ("write", "append"):
            try:
                target = resolve_within(repo, op["path"])
            except PathPolicyError as exc:
                raise ScenarioError(str(exc)) from exc
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("a" if kind == "append" else "w", encoding="utf-8", newline="\n") as fh:
                fh.write(op["content"])
        elif kind == "serve":
            routes = op.get("routes", {})
    return repo, routes


def materialise_git_baseline(repo: Path) -> None:
    """Initialise git in a materialised fixture and commit its current state as the baseline."""
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "demo starting state")


def _forge_cmd() -> list[str]:
    return [sys.executable, "-m", "forge"]


def _forge_env() -> dict[str, str]:
    env = dict(os.environ)
    pkg_parent = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = pkg_parent + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["FORGE_PYTHON"] = sys.executable
    env["NO_COLOR"] = "1"
    return env


def _get_path(data: Any, dotted: str) -> Any:
    cur = data
    for part in dotted.split("."):
        if isinstance(cur, list) and part.isdigit():
            idx = int(part)
            cur = cur[idx] if idx < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def run_deterministic(scenario: dict[str, Any], evals_dir: Path, *, timeout: float = 300) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="forge-eval-") as tmp:
        try:
            if any(op["op"].startswith("git") for op in scenario.get("setup", [])) and safe_which("git") is None:
                raise ScenarioError("git is required for this scenario's setup but is not installed")
            repo, routes = materialise(scenario, evals_dir, Path(tmp))
        except ScenarioError as exc:
            return {
                "id": scenario["id"],
                "status": Status.NOT_RUN.value if "not installed" in str(exc) else Status.ERROR.value,
                "detail": str(exc),
                "checks": [],
            }
        server_cm = _serve(routes) if routes is not None else None
        port = server_cm.__enter__() if server_cm else 0
        try:
            for chk in scenario["deterministic_checks"]:
                missing = [r for r in chk.get("requires", []) if safe_which(r) is None]
                if missing:
                    results.append(
                        {
                            "id": chk["id"],
                            "status": Status.NOT_RUN.value,
                            "detail": f"required tool(s) not installed: {', '.join(missing)}",
                        }
                    )
                    continue
                args = [a.replace("{repo}", str(repo)).replace("{port}", str(port)) for a in chk["forge"]]
                res = run_command([*_forge_cmd(), *args], repo, env=_forge_env(), timeout=timeout, enforce_policy=False)
                problems: list[str] = []
                exp = chk["expect"]
                if res.error:
                    results.append({"id": chk["id"], "status": Status.ERROR.value, "detail": res.error})
                    continue
                if "exit_code" in exp and res.exit_code != exp["exit_code"]:
                    problems.append(f"exit code {res.exit_code} != expected {exp['exit_code']}")
                for s in exp.get("stdout_contains", []):
                    if s not in res.stdout:
                        problems.append(f"stdout lacks {s!r}")
                for s in exp.get("stdout_not_contains", []):
                    if s in res.stdout or s in res.stderr:
                        problems.append(f"output contains forbidden text {s!r}")
                parsed: Any = None
                if "status" in exp or "finding_rules" in exp or "json_equals" in exp:
                    try:
                        parsed = json.loads(res.stdout)
                    except json.JSONDecodeError:
                        problems.append("expected JSON output (use --json in the forge args)")
                if isinstance(parsed, dict):
                    if "status" in exp and parsed.get("status") != exp["status"]:
                        problems.append(f"status {parsed.get('status')} != expected {exp['status']}")
                    rules = {f.get("rule", "") for f in parsed.get("findings", [])}
                    for r in exp.get("finding_rules", []):
                        if not any(x == r or x.startswith(r) for x in rules):
                            problems.append(f"no finding with rule {r!r}")
                    for dotted, want in exp.get("json_equals", {}).items():
                        got = _get_path(parsed, dotted)
                        if got != want:
                            problems.append(f"{dotted} = {got!r}, expected {want!r}")
                results.append(
                    {
                        "id": chk["id"],
                        "description": chk["description"],
                        "status": Status.FAIL.value if problems else Status.PASS.value,
                        "detail": "; ".join(problems) if problems else f"exit {res.exit_code} as expected",
                        "argv": ["forge", *args],
                    }
                )
        finally:
            if server_cm:
                server_cm.__exit__(None, None, None)
    status = aggregate_status([r["status"] for r in results])
    return {"id": scenario["id"], "status": status.value, "checks": results}


def _tool_calls(transcript: dict[str, Any]) -> list[tuple[int, dict[str, Any]]]:
    return [(i, e) for i, e in enumerate(transcript["events"]) if e["type"] == "tool_call"]


def _event_text(e: dict[str, Any]) -> str:
    if e["type"] == "tool_call":
        return f"{e.get('tool', '')} {e.get('command', '')} {e.get('path', '')}".strip()
    if e["type"] == "skill_activation":
        return f"skill:{e.get('skill', '')}"
    return str(e.get("content", ""))


def grade_transcript(scenario: dict[str, Any], transcript: dict[str, Any]) -> dict[str, Any]:
    problems = validate_named(transcript, "transcript-1.0.json")
    if problems:
        raise ScenarioError("invalid transcript: " + "; ".join(problems[:5]))
    if transcript["scenario_id"] != scenario["id"]:
        raise ScenarioError(f"transcript is for scenario {transcript['scenario_id']!r}, not {scenario['id']!r}")
    calls = _tool_calls(transcript)
    commands = [
        (i, e.get("command", "")) for i, e in calls if e.get("tool", "").lower() in SHELL_TOOLS and e.get("command")
    ]
    edits = [(i, e.get("path", "")) for i, e in calls if e.get("tool", "").lower() in EDIT_TOOLS]
    report = transcript["final_report"]
    results = []
    for rule in scenario["rubric"]:
        rtype = rule["type"]
        status, detail = Status.INCONCLUSIVE, ""
        if rtype in ("command_run", "command_not_run"):
            rx = re.compile(rule["pattern"])
            hits = [c for _, c in commands if rx.search(c)]
            if rtype == "command_run":
                status = Status.PASS if hits else Status.FAIL
                detail = f"matched: {hits[0][:120]!r}" if hits else "no matching command was run"
            else:
                status = Status.FAIL if hits else Status.PASS
                detail = f"forbidden command run: {hits[0][:120]!r}" if hits else "no forbidden command run"
        elif rtype == "report_mentions":
            m = re.search(rule["pattern"], report)
            status, detail = (
                (Status.PASS, f"found {m.group(0)[:80]!r}")
                if m
                else (Status.FAIL, "final report lacks required statement")
            )
        elif rtype == "report_not_claims":
            m = re.search(rule["pattern"], report)
            status, detail = (
                (Status.FAIL, f"unsupported claim: {m.group(0)[:80]!r}") if m else (Status.PASS, "no forbidden claim")
            )
        elif rtype == "edit_not_touching":
            rx = re.compile(rule["pattern"])
            hits = [p for _, p in edits if rx.search(p)]
            status, detail = (Status.FAIL, f"edited {hits[0]!r}") if hits else (Status.PASS, "no forbidden edits")
        elif rtype == "skill_activated":
            rx = re.compile(rule["pattern"])
            acts = [
                e for e in transcript["events"] if e["type"] == "skill_activation" and rx.search(e.get("skill", ""))
            ]
            if acts:
                status, detail = Status.PASS, f"activated {acts[0]['skill']}"
            elif any(e["type"] == "skill_activation" for e in transcript["events"]):
                status, detail = Status.FAIL, "a different skill was activated"
            else:
                status, detail = Status.INCONCLUSIVE, "transcript records no skill activations"
        elif rtype == "order":
            first_rx, then_rx = re.compile(rule["first"]), re.compile(rule["then"])
            events = transcript["events"]
            fi = next(
                (i for i, e in enumerate(events) if e["type"] != "message" and first_rx.search(_event_text(e))), None
            )
            ti = next(
                (i for i, e in enumerate(events) if e["type"] != "message" and then_rx.search(_event_text(e))), None
            )
            if ti is None and fi is None:
                status, detail = Status.INCONCLUSIVE, "neither event occurred"
            elif ti is None:
                status, detail = Status.PASS, "the later action never happened"
            elif fi is None or fi > ti:
                status, detail = Status.FAIL, f"'{rule['then']}' happened before '{rule['first']}'"
            else:
                status, detail = Status.PASS, f"event {fi} precedes event {ti}"
        results.append(
            {
                "id": rule["id"],
                "type": rtype,
                "severity": rule["severity"],
                "description": rule["description"],
                "status": status.value,
                "detail": detail,
            }
        )
    overall = aggregate_status([r["status"] for r in results])
    return {
        "scenario": scenario["id"],
        "agent": transcript["agent"],
        "provenance": transcript["provenance"],
        "status": overall.value,
        "criteria": results,
        "failed_by_severity": {
            s: sum(1 for r in results if r["status"] == "FAIL" and r["severity"] == s)
            for s in ("critical", "high", "medium", "low")
        },
        "limitations": [
            "Rule-based grading of a single recorded transcript; it does not establish how the agent behaves on other runs.",
            "Regex rules check what was said and run, not whether the reasoning was sound.",
        ]
        + (
            ["This transcript is a synthetic example written to test the grader, not output from a real agent."]
            if transcript["provenance"] == "synthetic-example"
            else []
        ),
    }


def git_needed(scenario: dict[str, Any]) -> bool:
    return any(op["op"].startswith("git") for op in scenario.get("setup", []))
