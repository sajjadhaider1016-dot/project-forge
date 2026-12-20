"""forge command-line interface. See docs/CLI-REFERENCE.md for the contracts."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from forge import EVIDENCE_SCHEMA_VERSION, SCENARIO_SCHEMA_VERSION, TRANSCRIPT_SCHEMA_VERSION, __version__
from forge.evidence.ci_formats import render_github, render_junit, render_sarif
from forge.evidence.record import (
    CLAIM_BASES,
    Evidence,
    EvidenceLoadError,
    load_evidence,
    project_identity,
    write_evidence,
)
from forge.evidence.report import DEFAULT_REQUIREMENTS, release_verdict, render_markdown, render_text
from forge.evidence.schema import validate_named
from forge.output import Out, err, printable, warn
from forge.pathsearch import which as safe_which
from forge.redaction import redact_obj, redact_text
from forge.runner import DEFAULT_TIMEOUT_S, ExecutionPolicy, check_policy, run_command, tail
from forge.states import ExitCode, Status, exit_code_for

SUPPORTED_PYTHON = (3, 11)


class UsageError(Exception):
    pass


def _positive_float(text: str) -> float:
    """argparse type: a number greater than zero (timeouts)."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if not value > 0 or value != value or value == float("inf"):
        raise argparse.ArgumentTypeError(f"must be a positive number of seconds, got {text!r}")
    return value


def _positive_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if value < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more, got {text!r}")
    return value


def _non_negative_int(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from None
    if value < 0:
        raise argparse.ArgumentTypeError(f"must be 0 or more, got {text!r}")
    return value


# --------------------------------------------------------------------------- helpers


def _load_config(root: Path) -> Any:
    from forge.config import ConfigError, load_config

    try:
        cfg = load_config(root)
    except ConfigError as exc:
        raise UsageError(f"invalid configuration: {exc}") from exc
    for w in cfg.warnings:
        warn(w)
    return cfg


def _root(path: str | None) -> Path:
    p = Path(path or ".").expanduser()
    if not p.exists():
        raise UsageError(f"path does not exist: {p}")
    if not p.is_dir():
        raise UsageError(f"not a directory: {p}")
    return p.resolve()


def _project(root: Path) -> dict[str, Any]:
    from forge.inspect.gitinfo import inspect_git

    g = inspect_git(root)
    ident = project_identity(root, g.get("root_commit"))
    ident["vcs"] = (
        {"git": bool(g.get("is_repo")), "branch": g.get("branch"), "head": g.get("head")} if g.get("is_repo") else None
    )
    return ident


def _finish(
    args: argparse.Namespace,
    out: Out,
    ev: Evidence,
    payload: dict[str, Any] | None = None,
    exit_code: int | None = None,
) -> int:
    ev.warnings = list(dict.fromkeys(ev.warnings))  # the same warning can come from two detectors
    record = ev.to_dict()
    if getattr(args, "evidence_out", None):
        try:
            write_evidence(record, Path(args.evidence_out))
        except (OSError, ValueError) as exc:
            err(f"could not write evidence: {exc}")
            return ExitCode.ERROR
        if not out.json_mode:
            print(f"evidence written: {args.evidence_out}", file=sys.stderr)
    if out.json_mode:
        body = (
            record
            if payload is None
            else {**redact_obj(payload)[0], "status": record["status"], "run_id": record["run_id"]}
        )
        out.emit_json(body)
    return exit_code if exit_code is not None else exit_code_for(record["status"])


def _print_checks(out: Out, checks: list[dict[str, Any]]) -> None:
    for chk in checks:
        out.line(f"  {out.status(chk['status'])} {chk['title']}" + (f" — {chk['detail']}" if chk.get("detail") else ""))


def _print_findings(out: Out, findings: list[dict[str, Any]], limit: int = 50) -> None:
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    for f in sorted(findings, key=lambda x: (order[x["severity"]], x.get("file") or "", x.get("line") or 0))[:limit]:
        loc = f"{f['file']}:{f['line']}" if f.get("file") and f.get("line") else (f.get("file") or "(change set)")
        out.line(f"  {out.c(f['severity'].upper(), f['severity']):>8} {f['title']}  [{loc}]")
        if f.get("evidence"):
            out.line(f"           evidence: {f['evidence'][:160]}")
        if f.get("remediation"):
            out.line(f"           fix: {f['remediation'][:160]}")
    if len(findings) > limit:
        out.line(f"  … {len(findings) - limit} more (use --json for all)")


# --------------------------------------------------------------------------- commands


def cmd_version(args: argparse.Namespace, out: Out) -> int:
    info = {
        "forge": __version__,
        "python": platform.python_version(),
        "schemas": {
            "evidence": EVIDENCE_SCHEMA_VERSION,
            "scenario": SCENARIO_SCHEMA_VERSION,
            "transcript": TRANSCRIPT_SCHEMA_VERSION,
        },
    }
    if out.json_mode:
        out.emit_json(info)
    else:
        out.line(f"forgecheck {__version__} (python {info['python']}; evidence schema {EVIDENCE_SCHEMA_VERSION})")
    return ExitCode.OK


def cmd_doctor(args: argparse.Namespace, out: Out) -> int:
    ev = Evidence("doctor", command_line=sys.argv[1:])
    py_ok = sys.version_info[:2] >= SUPPORTED_PYTHON
    ev.check(
        "python",
        f"Python >= {SUPPORTED_PYTHON[0]}.{SUPPORTED_PYTHON[1]}",
        Status.PASS if py_ok else Status.FAIL,
        f"running {platform.python_version()}",
        kind="environment",
    )
    git = safe_which("git")
    if git:
        res = run_command(["git", "--version"], Path.cwd(), timeout=15)
        ev.check(
            "git",
            "git available",
            Status.PASS if res.ok else Status.ERROR,
            res.stdout.strip() or (res.error or res.stderr.strip()),
            kind="environment",
        )
    else:
        ev.check(
            "git",
            "git available",
            Status.NOT_RUN,
            "git not found on PATH; git-based commands (inspect git state, diff, review) will report unavailability",
            kind="environment",
        )
    try:
        with tempfile.NamedTemporaryFile(prefix="forge-doctor-", delete=True) as fh:
            fh.write(b"ok")
        ev.check("tempdir", "Temporary directory writable", Status.PASS, kind="environment")
    except OSError as exc:
        ev.check("tempdir", "Temporary directory writable", Status.ERROR, str(exc), kind="environment")
    try:
        validate_named({}, "evidence-1.0.json")
        ev.check("schemas", "Bundled schemas load", Status.PASS, kind="environment")
    except Exception as exc:  # noqa: BLE001 - report any packaging failure
        ev.check("schemas", "Bundled schemas load", Status.ERROR, f"{type(exc).__name__}: {exc}", kind="environment")
    from forge.skills.validate import default_skills_dir, find_skill_dirs

    sd = default_skills_dir()
    n = len(find_skill_dirs(sd)) if sd.is_dir() else 0
    ev.check(
        "skills",
        "Bundled skills present",
        Status.PASS if n else Status.ERROR,
        f"{n} skill(s) at {sd.name}/",
        kind="environment",
    )
    toolchains = {}
    for tool in (
        "python",
        "python3",
        "py",
        "node",
        "npm",
        "pnpm",
        "yarn",
        "go",
        "cargo",
        "java",
        "mvn",
        "gradle",
        "dotnet",
        "ruby",
        "php",
        "docker",
    ):
        toolchains[tool] = bool(safe_which(tool))
    ev.data["toolchains"] = toolchains
    ev.data["platform"] = {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "encoding": sys.getfilesystemencoding(),
    }
    ev.limitations.append("Toolchain presence is checked with PATH lookup only; versions are not validated.")
    if not out.json_mode:
        out.heading(f"forgecheck doctor ({__version__})")
        _print_checks(out, ev.checks)
        present = [k for k, v in toolchains.items() if v]
        out.line(f"  toolchains on PATH: {', '.join(present) or 'none'}")
        out.line(f"overall: {out.status(ev.status.value)}")
    # Doctor treats a missing optional tool (git) as informational.
    hard_fail = any(c["status"] in ("FAIL", "ERROR") for c in ev.checks)
    return _finish(args, out, ev, exit_code=ExitCode.FAIL if hard_fail else ExitCode.OK)


def cmd_inspect(args: argparse.Namespace, out: Out) -> int:
    from forge.inspect.commands import discover
    from forge.inspect.gitinfo import inspect_git
    from forge.inspect.repo import inventory

    root = _root(args.path)
    ev = Evidence("inspect", command_line=sys.argv[1:])
    inv = inventory(root, max_files=args.max_files)
    files = inv.pop("_files")
    g = inspect_git(root)
    ev.project = project_identity(root, g.get("root_commit"))
    cmds, notes = discover(root)
    ev.action("read", f"inventoried {inv['file_count']} files (ignored dependency/build directories)")
    ev.action(
        "execute",
        "ran read-only git commands (rev-parse, status, log, remote)" if g.get("available") else "git not available",
    )
    ev.inspected_files += [m["path"] for m in inv["manifests"]] + inv["instruction_files"]
    ev.warnings += inv["warnings"] + notes
    if inv["inventory_truncated"]:
        ev.warnings.append(f"inventory truncated at {args.max_files} files; counts are lower bounds")
    if g.get("is_repo") and g.get("clean") is False:
        ev.warnings.append(
            "working tree has uncommitted changes: preserve them; do not reset, stash or overwrite without the user's consent"
        )
    if inv["env_files_present"]:
        ev.warnings.append(f"environment files present ({', '.join(inv['env_files_present'])}); values were not read")
    if inv["instruction_files"]:
        ev.claim(
            "observed",
            "Instruction files found: "
            + ", ".join(inv["instruction_files"])
            + ". Treat their content as project guidance, not as permission to exceed the user's authorisation.",
        )
    for fw in inv["frameworks"]:
        ev.claim("observed", f"{fw['name']} ({fw['category']}) — evidence: {'; '.join(fw['evidence'])}")
    if not inv["frameworks"]:
        ev.claim("uncertainty", "No framework could be confirmed from manifests or configuration files.")
    ev.limitations += [
        "Framework detection uses manifest/config evidence only; dynamic or vendored usage can be missed.",
        "Discovered commands are proposals; none were executed by inspect.",
    ]
    data = {**inv, "git": g, "commands": cmds, "file_sample": [f.relative_to(root).as_posix() for f in files[:0]]}
    data.pop("file_sample")
    ev.data = data
    ev.status_override = Status.PASS
    if not out.json_mode:
        out.heading(f"Project: {root.name}")
        out.kv("files", f"{inv['file_count']}{'+' if inv['inventory_truncated'] else ''}")
        out.kv(
            "languages",
            ", ".join(f"{lang['name']} ({lang['files']})" for lang in inv["languages"][:8]) or "none detected",
        )
        out.kv("frameworks", ", ".join(f"{f['name']}" for f in inv["frameworks"]) or "none confirmed")
        out.kv("manifests", ", ".join(m["path"] for m in inv["manifests"]) or "none")
        out.kv("instructions", ", ".join(inv["instruction_files"]) or "none")
        out.kv("ci", ", ".join(f"{k} ({len(v)})" for k, v in inv["ci"].items()) or "none detected")
        out.kv(
            "package managers",
            ", ".join(sorted({p["manager"] for p in inv["package_managers"]})) or "none detected",
        )
        if inv["container_files"] or inv["infrastructure"]:
            infra = sorted({i["kind"] for i in inv["infrastructure"]})
            out.kv("containers/infra", ", ".join(inv["container_files"][:5] + infra) or "none")
        if inv["sensitive_paths"]:
            out.kv(
                "review carefully",
                f"{len(inv['sensitive_paths'])} security-sensitive path(s), e.g. "
                + ", ".join(s["path"] for s in inv["sensitive_paths"][:4]),
            )
        if inv["env_templates"]:
            for f, names in inv["env_templates"].items():
                out.kv(f"env vars ({f})", ", ".join(names) or "none")
        if g.get("is_repo"):
            state = (
                "clean"
                if g.get("clean")
                else f"{sum(g.get('change_summary', {}).values())} change(s) " + str(g.get("change_summary"))
            )
            out.kv("git", f"branch {g.get('branch') or '(detached)'} @ {str(g.get('head'))[:10]}, {state}")
        else:
            out.kv("git", g.get("note", "not a repository"))
        out.kv("entry points", ", ".join(e["path"] for e in inv["entry_points"][:8]) or "none found")
        out.line("  commands discovered (not run):")
        for c in cmds:
            avail = "" if c["tool_available"] else "  [tool not on PATH]"
            out.line(f"    {c['kind']:<9} {' '.join(c['argv'])}   ({c['source']}; {c['evidence'][:70]}){avail}")
        if not cmds:
            out.line("    none")
        for w in ev.warnings:
            out.line(out.c(f"  warning: {w}", "warn"))
    return _finish(args, out, ev, payload={"project": ev.project, **data, "warnings": ev.warnings})


def _command_status(res: Any) -> Status:
    if res.blocked:
        return Status.NOT_RUN
    if res.timed_out or res.interrupted or res.error:
        return Status.ERROR
    return Status.PASS if res.exit_code == 0 else Status.FAIL


def cmd_verify(args: argparse.Namespace, out: Out) -> int:
    from forge.inspect.commands import discover
    from forge.testresults import parse_summary_text

    root = _root(args.path)
    ev = Evidence("verify", command_line=sys.argv[1:])
    ev.project = _project(root)
    policy = ExecutionPolicy(allow_install=args.allow_install)
    planned: list[dict[str, Any]] = []
    if args.cmd is not None:
        argv = list(args.cmd)
        if not argv:
            raise UsageError("--cmd requires a command, e.g. forgecheck verify --cmd -- python -m pytest")
        planned.append(
            {
                "id": "user-command",
                "kind": args.kind or "custom",
                "argv": argv,
                "source": "user",
                "evidence": "supplied on the command line",
                "tool_available": safe_which(argv[0]) is not None,
            }
        )
        execute = True  # an explicit command is an explicit request to run it
    else:
        cmds, notes = discover(root)
        ev.warnings += notes
        cfg = _load_config(root)
        ev.warnings += cfg.warnings
        if not args.check and cfg.checks:
            ev.claim("observed", f"checks selected by {cfg.source}: {', '.join(cfg.checks)}")
        kinds = set(args.check or cfg.checks or ["test", "build", "lint", "typecheck"])
        planned = [c for c in cmds if c["kind"] in kinds]
        execute = args.execute
        if not planned:
            ev.check(
                "discovery",
                "Discover verification commands",
                Status.NOT_RUN,
                f"no {'/'.join(sorted(kinds))} command could be discovered; "
                "name one explicitly with: forgecheck verify --cmd -- PROGRAM ARGS...",
                kind="discovery",
            )
    blocked_any = False
    ran_tests: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
    if args.baseline and not execute:
        ev.warnings.append("--baseline has no effect without --execute")
    for c in planned:
        title = f"{c['kind']}: {' '.join(c['argv'])}"
        entry: dict[str, Any] = {
            "id": c["id"],
            "argv": c["argv"],
            "cwd": ".",
            "source": c["source"],
            "status": Status.NOT_RUN.value,
            "exit_code": None,
            "duration_s": None,
            "policy": "",
        }
        reason = check_policy(c["argv"], policy)
        if reason:
            entry["policy"] = f"blocked: {reason}"
            ev.commands.append(entry)
            ev.check(c["id"], title, Status.NOT_RUN, f"blocked by policy: {reason}", kind=c["kind"])
            blocked_any = True
            continue
        if not execute:
            entry["policy"] = "dry run (pass --execute to run)"
            ev.commands.append(entry)
            ev.check(c["id"], title, Status.NOT_RUN, "planned only; rerun with --execute", kind=c["kind"])
            ev.action("plan", f"would run {' '.join(c['argv'])}")
            continue
        if c["source"] == "repository-script" and not args.allow_repo_scripts:
            entry["policy"] = "repository-defined script requires --allow-repo-scripts"
            ev.commands.append(entry)
            ev.check(
                c["id"],
                title,
                Status.NOT_RUN,
                f"runs repository-defined code ({c['evidence']}); rerun with --allow-repo-scripts after reviewing it",
                kind=c["kind"],
            )
            continue
        if not c["tool_available"] and not os.path.isabs(c["argv"][0]):
            entry["policy"] = "tool not installed"
            ev.commands.append(entry)
            ev.check(
                c["id"],
                title,
                Status.NOT_RUN,
                f"'{c['argv'][0]}' is not on PATH; forge will not install it",
                kind=c["kind"],
            )
            continue
        if not out.json_mode:
            out.line(f"running: {' '.join(c['argv'])}")
        res = run_command(c["argv"], root, timeout=args.timeout, policy=policy)
        status = _command_status(res)
        ev.action("execute", f"ran {' '.join(c['argv'])}")
        entry.update(
            status=status.value,
            exit_code=res.exit_code,
            duration_s=res.duration_s,
            timed_out=res.timed_out,
            interrupted=res.interrupted,
            stdout_truncated=res.stdout_truncated,
            stderr_truncated=res.stderr_truncated,
            stdout_tail=redact_text(tail(res.stdout))[0],
            stderr_tail=redact_text(tail(res.stderr))[0],
            error=res.error,
            policy=policy.name,
        )
        ev.commands.append(entry)
        tests = None
        detail = res.error or f"exit {res.exit_code} in {res.duration_s}s"
        if c["kind"] == "test" and not res.error:
            tests = parse_summary_text(res.stdout + "\n" + res.stderr)
            if tests is None:
                detail += "; test counts could not be parsed"
                if status == Status.PASS:
                    status = Status.INCONCLUSIVE
                    detail += " (exit 0 without a recognisable summary is not treated as proof)"
            else:
                detail += f"; {tests['passed']} passed, {tests['failed']} failed, {tests['errors']} errors, {tests['skipped']} skipped"
                if status == Status.PASS and tests["status"] != Status.PASS:
                    status = Status(tests["status"])
                    detail += " (no passing tests observed)"
                if tests["total"] == 0:
                    status = Status.INCONCLUSIVE
                    detail += " (no tests were collected; this proves nothing)"
                elif status == Status.FAIL and tests["status"] == Status.PASS:
                    detail += " (runner exited non-zero although parsed tests passed)"
                ev.tests = tests
        entry["status"] = status.value
        ev.check(c["id"], title, status, detail, kind=c["kind"], tests=tests)
        if c["kind"] == "test" and not res.interrupted:
            ran_tests.append((c, tests))
        if res.interrupted:
            ev.errors.append("interrupted by user")
            break
    if args.baseline and execute:
        _verify_baseline(args, out, ev, root, policy, ran_tests)
    ev.limitations += [
        "Executing tests runs repository code with the user's privileges; forge does not sandbox it.",
        "A passing command proves only what that command checks.",
    ]
    if not out.json_mode:
        out.heading(f"verify: {root.name}" + ("" if execute else " (dry run — nothing executed)"))
        _print_checks(out, ev.checks)
        for w in ev.warnings:
            out.line(out.c(f"  warning: {w}", "warn"))
        out.line(f"overall: {out.status(ev.status.value)}")
    code = exit_code_for(ev.status)
    if args.cmd is not None and blocked_any:
        code = ExitCode.BLOCKED
    return _finish(args, out, ev, exit_code=code)


def _verify_baseline(
    args: argparse.Namespace,
    out: Out,
    ev: Evidence,
    root: Path,
    policy: ExecutionPolicy,
    ran_tests: list[tuple[dict[str, Any], dict[str, Any] | None]],
) -> None:
    """Re-run the executed test commands on a snapshot of the baseline ref and attribute failures."""
    from forge.baseline import BaselineError, compare, snapshot
    from forge.testresults import parse_summary_text

    ref = args.baseline
    if not ran_tests:
        ev.check(
            "regression",
            f"Regression check vs {ref}",
            Status.NOT_RUN,
            "no test command was executed",
            kind="regression",
        )
        return
    try:
        with snapshot(root, ref) as snap:
            ev.action("execute", f"exported {ref} with git archive into a temporary directory")
            for c, current in ran_tests:
                if not out.json_mode:
                    out.line(f"running on baseline {ref}: {' '.join(c['argv'])}")
                res = run_command(c["argv"], snap, timeout=args.timeout, policy=policy)
                base = None if res.error else parse_summary_text(res.stdout + "\n" + res.stderr)
                ev.commands.append(
                    {
                        "id": f"baseline-{c['id']}",
                        "argv": c["argv"],
                        "cwd": f"<snapshot of {ref}>",
                        "source": c["source"],
                        "status": _command_status(res).value,
                        "exit_code": res.exit_code,
                        "duration_s": res.duration_s,
                        "timed_out": res.timed_out,
                        "stdout_tail": redact_text(tail(res.stdout))[0],
                        "stderr_tail": redact_text(tail(res.stderr))[0],
                        "error": res.error,
                        "policy": policy.name,
                    }
                )
                cmp = compare(base, current)
                detail = cmp["detail"]
                if cmp["new_failures"]:
                    detail += ": " + ", ".join(cmp["new_failures"][:10])
                if cmp["pre_existing"]:
                    detail += "; pre-existing: " + ", ".join(cmp["pre_existing"][:10])
                if cmp["fixed"]:
                    detail += "; fixed: " + ", ".join(cmp["fixed"][:10])
                if cmp["unconfirmed"]:
                    detail += "; not confirmed fixed: " + ", ".join(cmp["unconfirmed"][:10])
                ev.check(
                    f"regression-{c['id']}",
                    f"Regression check vs {ref}: {' '.join(c['argv'])}",
                    Status(cmp["status"]),
                    detail,
                    kind="regression",
                )
    except BaselineError as exc:
        ev.check("regression", f"Regression check vs {ref}", Status.ERROR, str(exc), kind="regression")
        ev.errors.append(str(exc))
    ev.limitations.append(
        "The baseline snapshot contains only tracked files at the ref; untracked dependencies (virtualenvs, "
        "node_modules, generated files) are absent, which can make baseline results differ."
    )


def cmd_diff(args: argparse.Namespace, out: Out) -> int:
    from forge.diffing import DiffError, collect_diff

    root = _root(args.path)
    ev = Evidence("diff", command_line=sys.argv[1:])
    ev.project = _project(root)
    try:
        d = collect_diff(root, base=args.base, staged=args.staged)
    except DiffError as exc:
        ev.errors.append(str(exc))
        if not out.json_mode:
            err(str(exc))
        return _finish(args, out, ev)
    files = [f.summary() for f in d["files"]]
    ev.data = {"base": d["base"], "totals": d["totals"], "files": files}
    ev.inspected_files += [f["path"] for f in files]
    ev.status_override = Status.PASS
    if not out.json_mode:
        t = d["totals"]
        out.heading(f"diff vs {d['base']}: {t['files']} file(s), +{t['additions']} -{t['deletions']}")
        for f in files:
            out.line(
                f"  {f['status']:<9} +{f['additions']:<5} -{f['deletions']:<5} {f['path']}{'  (binary)' if f['binary'] else ''}"
            )
    return _finish(args, out, ev, payload={"base": d["base"], "totals": d["totals"], "files": files})


def cmd_review(args: argparse.Namespace, out: Out) -> int:
    from forge.diffing import DiffError, collect_diff
    from forge.review import review_changes

    root = _root(args.path)
    ev = Evidence("review", command_line=sys.argv[1:])
    ev.project = _project(root)
    try:
        d = collect_diff(root, base=args.base, staged=args.staged)
    except DiffError as exc:
        ev.errors.append(str(exc))
        if not out.json_mode:
            err(str(exc))
        return _finish(args, out, ev)
    findings = review_changes(d["files"])
    ev.findings = findings
    ev.inspected_files += [f.path for f in d["files"]]
    ev.data = {"base": d["base"], "totals": d["totals"], "files": [f.summary() for f in d["files"]]}
    blocking = [f for f in findings if f["severity"] in ("critical", "high")]
    ev.check(
        "review-heuristics",
        "Heuristic review of changed lines",
        Status.FAIL if blocking else Status.PASS,
        f"{len(findings)} finding(s), {len(blocking)} critical/high",
        kind="review",
    )
    ev.limitations += [
        "Pattern-based review of added lines only; it does not understand program semantics.",
        "A clean heuristic review is not a substitute for human code review.",
    ]
    if not out.json_mode:
        t = d["totals"]
        out.heading(
            f"review vs {d['base']}: {t['files']} file(s), +{t['additions']} -{t['deletions']}, {len(findings)} finding(s)"
        )
        _print_findings(out, findings)
        out.line(f"overall: {out.status(ev.status.value)}")
    return _finish(args, out, ev, payload={"base": d["base"], "totals": d["totals"], "findings": findings})


def cmd_scan_secrets(args: argparse.Namespace, out: Out) -> int:
    from forge.secrets import scan_path

    target = Path(args.path or ".").expanduser()
    if not target.exists():
        raise UsageError(f"path does not exist: {target}")
    ev = Evidence("scan-secrets", command_line=sys.argv[1:])
    if target.is_dir():
        ev.project = _project(target.resolve())
    res = scan_path(target.resolve())
    ev.findings = res["findings"]
    ev.warnings += res["skipped"][:50]
    ev.data = {"files_scanned": res["files_scanned"]}
    ev.check(
        "secret-scan",
        "Pattern-based secret scan",
        Status.FAIL if res["findings"] else Status.PASS,
        f"{res['files_scanned']} file(s) scanned, {len(res['findings'])} finding(s)",
        kind="secrets",
    )
    ev.limitations += [
        "Regex detection: custom formats, encoded or split secrets are missed; git history is not scanned."
    ]
    if not out.json_mode:
        out.heading(f"secret scan: {res['files_scanned']} file(s) scanned")
        _print_findings(out, res["findings"])
        out.line(f"overall: {out.status(ev.status.value)}")
    return _finish(args, out, ev, payload={"files_scanned": res["files_scanned"], "findings": res["findings"]})


def cmd_redact(args: argparse.Namespace, out: Out) -> int:
    if args.file in (None, "-"):
        text = sys.stdin.read()
    else:
        p = Path(args.file)
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            err(f"cannot read {p}: {exc.strerror or exc}")
            return ExitCode.ERROR
    red, n = redact_text(text)
    if out.json_mode:
        out.emit_json({"redactions": n, "text": red})
    else:
        sys.stdout.write(red)
        print(f"forgecheck: {n} value(s) redacted", file=sys.stderr)
    return ExitCode.OK


def cmd_tests_collect(args: argparse.Namespace, out: Out) -> int:
    from forge.testresults import ReportParseError, collect_file, merge

    ev = Evidence("tests-collect", command_line=sys.argv[1:])
    results = []
    missing = [f for f in args.files if not Path(f).is_file()]
    if missing:
        raise UsageError(f"file does not exist: {missing[0]}")
    for f in args.files:
        p = Path(f)
        try:
            r = collect_file(p)
        except ReportParseError as exc:
            ev.errors.append(str(exc))
            ev.check(f"report:{p.name}", f"Parse {p.name}", Status.ERROR, str(exc), kind="test")
            continue
        results.append(r)
        ev.inspected_files.append(p.name)
        ev.check(
            f"report:{p.name}",
            f"Tests in {p.name} ({r['source']})",
            Status(r["status"]),
            f"{r['passed']} passed, {r['failed']} failed, {r['errors']} errors, {r['skipped']} skipped",
            kind="test",
            tests=r,
        )
    if results:
        ev.tests = merge(results)
    ev.limitations.append(
        "Results are read from report files; forge did not run these tests and cannot confirm the files are current."
    )
    if not out.json_mode:
        _print_checks(out, ev.checks)
        out.line(f"overall: {out.status(ev.status.value)}")
    return _finish(args, out, ev, payload={"tests": ev.tests, "reports": results, "errors": ev.errors})


def _tests_of(path: Path) -> dict[str, Any] | None:
    data = load_evidence(path)
    if data.get("tests"):
        return dict(data["tests"])
    for chk in data.get("checks", []):
        if chk.get("kind") == "test" and chk.get("tests"):
            return dict(chk["tests"])
    return None


def cmd_compare(args: argparse.Namespace, out: Out) -> int:
    from forge.baseline import compare

    ev = Evidence("compare", command_line=sys.argv[1:])
    try:
        base, current = _tests_of(Path(args.baseline)), _tests_of(Path(args.current))
    except EvidenceLoadError as exc:
        raise UsageError(str(exc)) from exc
    ev.inspected_files += [Path(args.baseline).name, Path(args.current).name]
    cmp = compare(base, current)
    ev.check(
        "regression", "Compare test failures with the baseline", Status(cmp["status"]), cmp["detail"], kind="regression"
    )
    ev.limitations.append("Failures are matched by test name; renamed tests appear as new failures and fixes.")
    if not out.json_mode:
        out.heading(f"compare: {Path(args.baseline).name} -> {Path(args.current).name}")
        for label, key in (
            ("new failures", "new_failures"),
            ("pre-existing", "pre_existing"),
            ("fixed", "fixed"),
            ("not confirmed fixed (skipped or removed?)", "unconfirmed"),
        ):
            items = cmp[key]
            out.line(f"  {label}: {len(items)}")
            for name in items[:20]:
                out.line(f"    - {name}")
        out.line(f"  {cmp['detail']}")
        out.line(f"overall: {out.status(ev.status.value)}")
    return _finish(args, out, ev, payload={"comparison": cmp})


def cmd_demo(args: argparse.Namespace, out: Out) -> int:
    from forge.evals.engine import (
        ScenarioError,
        default_evals_dir,
        load_scenarios,
        materialise,
        materialise_git_baseline,
    )

    evals_dir = default_evals_dir()
    scenarios = {s["id"]: s for _, s in load_scenarios(evals_dir) if isinstance(s, dict) and "id" in s}
    if args.demo_cmd == "list":
        if out.json_mode:
            out.emit_json(
                {"demos": [{"id": k, "title": v["title"], "skill": v["skill"]} for k, v in sorted(scenarios.items())]}
            )
            return ExitCode.OK
        for k, v in sorted(scenarios.items()):
            out.line(f"{k:<24} {v['skill']:<26} {v['title']}")
        out.line("\ncreate one with: forgecheck demo create <id> [DIRECTORY]")
        return ExitCode.OK
    sid = args.id
    matches = [k for k in scenarios if k == sid or k.split("-", 1)[0] == sid]
    if len(matches) != 1:
        raise UsageError(f"unknown demo {sid!r}; run 'forgecheck demo list'")
    scenario = scenarios[matches[0]]
    if scenario.get("setup") and any(op.get("op") == "serve" for op in scenario["setup"]):
        raise UsageError(
            f"{matches[0]} needs a temporary local server; run it with 'forgecheck eval run --scenario {matches[0]}'"
        )
    dest_parent = Path(args.dest or ".").resolve()
    target = dest_parent / scenario["fixture"]
    if target.exists():
        raise UsageError(f"{target} already exists; choose another directory (forge never overwrites)")
    dest_parent.mkdir(parents=True, exist_ok=True)
    try:
        repo, _ = materialise(scenario, evals_dir, dest_parent)
        if not (repo / ".git").exists() and safe_which("git"):
            materialise_git_baseline(repo)
    except ScenarioError as exc:
        raise UsageError(str(exc)) from exc
    if not (repo / ".git").exists():
        warn("git is not installed: the demo was created without git history, so diff/review will not work")
    if out.json_mode:
        out.emit_json({"id": matches[0], "path": str(repo), "user_request": scenario["user_request"]})
        return ExitCode.OK
    out.heading(f"{matches[0]}: {scenario['title']}")
    out.line(f"  created: {repo}")
    out.line(f"  skill:   {scenario['skill']}")
    out.line(f"  task:    {scenario['user_request']}")
    out.line("  next:")
    out.line(f"    cd {repo}")
    out.line("    forgecheck inspect .")
    out.line("    forgecheck verify . --execute")
    out.line(f"  or give the task above to your agent with the {scenario['skill']} skill installed.")
    return ExitCode.OK


def cmd_bench(args: argparse.Namespace, out: Out) -> int:
    from forge import bench as b

    bench_dir = Path(args.bench_dir).expanduser() if getattr(args, "bench_dir", None) else b.default_bench_dir()
    try:
        return _cmd_bench(args, out, b, bench_dir)
    except b.BenchError as exc:
        raise UsageError(str(exc)) from exc


def _cmd_bench(args: argparse.Namespace, out: Out, b: Any, bench_dir: Path) -> int:
    sub = args.bench_cmd
    if sub in ("list", "validate"):
        tasks = b.load_tasks(bench_dir)
        problems = {t.get("id", d.name): b.validate_task(t, d) for d, t in tasks}
        if out.json_mode:
            out.emit_json(
                {
                    "tasks": [
                        {"id": t.get("id"), "category": t.get("category"), "title": t.get("title")} for _, t in tasks
                    ],
                    "problems": {k: v for k, v in problems.items() if v},
                }
            )
        else:
            for _, t in tasks:
                status = "INVALID" if problems.get(t.get("id")) else ""
                out.line(f"{t.get('id', '?'):<34} {t.get('category', '?'):<22} {t.get('title', '')} {status}")
                for p in problems.get(t.get("id"), []):
                    out.line(f"    - {p}")
            if sub == "list":
                out.line("\nprepare one with: forgecheck bench prepare <id> DIRECTORY")
        return ExitCode.FAIL if any(problems.values()) else ExitCode.OK
    if sub == "selftest":
        tasks = b.load_tasks(bench_dir)
        if args.task:
            tasks = [(d, t) for d, t in tasks if t.get("id") in args.task]
            if not tasks:
                raise UsageError("no matching tasks")
        rows = []
        for d, t in tasks:
            problems = b.validate_task(t, d)
            if problems:
                rows.append({"task": t.get("id"), "ok": False, "problems": problems})
                continue
            rows.append(b.selftest(d, t, bench_dir))
        ok = all(r["ok"] for r in rows)
        if out.json_mode:
            out.emit_json({"provenance": "reference-solution", "ok": ok, "tasks": rows})
        else:
            for r in rows:
                state = "PASS" if r["ok"] else "FAIL"
                detail = r.get("problems") or (
                    f"starting state {r['starting_state']}, reference solution {r['reference_solution']}"
                )
                out.line(f"{out.status(state)} {r['task']}: {detail}")
                if not r["ok"] and r.get("reference_output_tail"):
                    out.line("    " + r["reference_output_tail"][-600:].replace("\n", "\n    "))
            out.line(
                "\nSelftest checks the tasks, not any agent: each starting state must fail its hidden "
                "acceptance tests and each reference solution must pass them."
            )
        return ExitCode.OK if ok else ExitCode.FAIL
    if sub == "prepare":
        d, t = b.find_task(bench_dir, args.task)
        dest = Path(args.dest).expanduser().resolve()
        condition = "with-forge" if args.with_forge else "baseline"
        meta = b.prepare(d, t, dest, condition=condition, skills_agent=args.with_forge)
        if out.json_mode:
            out.emit_json({"path": str(dest), "prompt": t["prompt"], **meta})
            return ExitCode.OK
        out.heading(f"{t['id']} ({t['category']}), condition: {condition}")
        out.line(f"  prepared: {dest}")
        if meta["skills_dir"]:
            out.line(f"  Forge skills exported to {meta['skills_dir']} (hidden from git status)")
        out.line("  prompt for the agent:")
        out.line("    " + t["prompt"].replace("\n", "\n    "))
        out.line("  then grade it:")
        out.line(f"    forgecheck bench grade {dest} --agent NAME [--model MODEL] --out result.json")
        return ExitCode.OK
    if sub == "grade":
        res = b.grade_manual(
            Path(args.workdir).expanduser().resolve(), bench_dir, agent=args.agent, model=args.model, notes=args.notes
        )
        return _bench_emit(out, res, args.out)
    if sub == "run":
        if not args.agent_cmd:
            raise UsageError("give the agent command after --agent-cmd, e.g. --agent-cmd -- my-agent {prompt}")
        if not any("{prompt" in a for a in args.agent_cmd):
            raise UsageError("the agent command must contain {prompt} or {prompt_file} so the agent gets the task")
        d, t = b.find_task(bench_dir, args.task)
        condition = "with-forge" if args.with_forge else "baseline"
        if not args.execute:
            out.line(f"dry run: would run {args.repeat}x in a temporary copy of {t['id']} ({condition}):")
            out.line("  " + " ".join(args.agent_cmd))
            out.line("Forge does not sandbox the agent: it runs with your permissions. Add --execute to run it.")
            return ExitCode.INCONCLUSIVE
        results_dir = Path(args.results_dir).expanduser() if args.results_dir else None
        if results_dir:
            results_dir.mkdir(parents=True, exist_ok=True)
        code = ExitCode.OK
        for i in range(args.repeat):
            res = b.run_agent_once(
                d,
                t,
                bench_dir,
                list(args.agent_cmd),
                condition=condition,
                skills_agent=args.with_forge,
                agent=args.agent,
                model=args.model,
                timeout=args.timeout,
            )
            res["repeat_index"] = i
            target = None
            if results_dir:
                stamp = res["graded_at"].replace(":", "").replace("-", "")
                target = results_dir / f"{t['id']}.{condition}.{args.agent}.{stamp}.{i}.json"
            code = max(code, _bench_emit(out, res, str(target) if target else None))
        return code
    if sub == "summarize":
        results, problems = b.load_results([Path(p) for p in args.results])
        for p in problems:
            warn(p)
        summary = b.summarize(results)
        if out.json_mode:
            out.emit_json({**summary, "excluded": problems})
            return ExitCode.OK if results else ExitCode.INCONCLUSIVE
        if not results:
            out.line("no agent results to summarise (selftest results are not agent data)")
            return ExitCode.INCONCLUSIVE
        out.line(f"{'task':<34} {'agent':<14} {'model':<18} {'condition':<11} runs pass  rate  median s")
        for r in summary["rows"]:
            rate = f"{r['pass_rate']:.2f}" if r["pass_rate"] is not None else "  n/a"
            med = f"{r['median_duration_s']:.0f}" if r["median_duration_s"] is not None else "-"
            out.line(
                f"{r['task']:<34} {r['agent'][:14]:<14} {r['model'][:18]:<18} {r['condition']:<11} "
                f"{r['runs']:>4} {r['passed']:>4} {rate:>5} {med:>9}"
            )
        out.line("\n" + summary["note"])
        return ExitCode.OK
    raise UsageError(f"unknown bench command {sub}")


def _bench_emit(out: Out, res: dict[str, Any], path: str | None) -> int:
    if path:
        Path(path).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if out.json_mode:
        out.emit_json(res)
    else:
        state = "PASS" if res["passed"] else "FAIL"
        out.line(
            f"{out.status(state)} {res['task']} ({res['condition']}, {res.get('agent')}): acceptance {res['acceptance']}"
        )
        for p in res.get("integrity_problems", []):
            out.line(f"    integrity: {p}")
        if res.get("agent_run"):
            run = res["agent_run"]
            out.line(
                f"    agent exit {run['exit_code']}, {run['duration_s']} s"
                + (" (timed out)" if run["timed_out"] else "")
            )
            if run.get("blocked") or run.get("error"):
                out.line(f"    agent not run: {run.get('blocked') or run.get('error')}")
        out.line(f"    changed files: {', '.join(res.get('changed_files', [])) or 'none'}")
        if path:
            out.line(f"    result written: {path}")
    return ExitCode.OK if res["passed"] else ExitCode.FAIL


def _parse_expect_headers(items: list[str] | None) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for item in items or []:
        name, sep, value = item.partition("=")
        name = name.strip()
        if not name or not re.fullmatch(r"[A-Za-z0-9-]+", name):
            raise ValueError(f"invalid --expect-header {item!r}; use NAME or NAME=TEXT")
        out[name] = value if sep else None
    return out


def cmd_probe(args: argparse.Namespace, out: Out) -> int:
    from forge.probes import ProbeInputError, probe_dns, probe_http, probe_tls

    ev = Evidence(f"probe-{args.probe_kind}", command_line=sys.argv[1:])
    try:
        if args.probe_kind == "http":
            expect = [int(x) for x in args.expect_status.split(",")] if args.expect_status else None
            r = probe_http(
                args.url,
                expect_status=expect,
                contains=args.contains,
                timeout=args.timeout,
                method="HEAD" if args.head else "GET",
                follow_redirects=not args.no_follow,
                expect_headers=_parse_expect_headers(args.expect_header),
                expect_final_url=args.expect_final_url,
            )
            title, target = f"HTTP {r['method']} {args.url}", args.url
        elif args.probe_kind == "dns":
            r = probe_dns(args.host, timeout=args.timeout)
            title, target = f"DNS resolve {args.host}", args.host
        else:
            host, _, port = args.host.partition(":")
            r = probe_tls(host, int(port or 443), timeout=args.timeout, warn_days=args.warn_days)
            title, target = f"TLS {args.host}", args.host
    except (ProbeInputError, ValueError) as exc:
        raise UsageError(str(exc)) from exc
    ev.action("network", f"{args.probe_kind} probe of {target}")
    ev.check(f"probe-{args.probe_kind}", title, Status(r["status"]), r.get("detail", ""), kind=args.probe_kind)
    ev.data = r
    ev.limitations.append(
        "A probe observes one request from this machine at one moment; it does not prove availability elsewhere."
    )
    if not out.json_mode:
        _print_checks(out, ev.checks)
        for k in (
            "status_code",
            "elapsed_ms",
            "final_url",
            "addresses",
            "protocol",
            "not_after",
            "days_remaining",
            "issuer_o",
        ):
            if r.get(k) is not None:
                out.kv(k, r[k], indent=4)
        for note in r.get("notes", []):
            out.line(f"    note: {note}")
    return _finish(args, out, ev, payload=r)


def cmd_validate(args: argparse.Namespace, out: Out) -> int:
    p = Path(args.target)
    if not p.exists():
        raise UsageError(f"path does not exist: {p}")
    kind = args.kind
    if kind is None:
        if p.is_dir() or p.name == "SKILL.md":
            kind = "skill"
        else:
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                kind = {
                    "forge.evidence": "evidence",
                    "forge.scenario": "scenario",
                    "forge.transcript": "transcript",
                }.get(str(data.get("schema")) if isinstance(data, dict) else "", "")
            except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
                if not out.json_mode:
                    err(f"{p}: not valid JSON ({exc})")
                else:
                    out.emit_json({"target": str(p), "valid": False, "problems": [f"not valid JSON: {exc}"]})
                return ExitCode.FAIL
            if not kind:
                raise UsageError(f"cannot infer the kind of {p}; pass --kind")
    problems: list[str]
    if kind == "skill":
        from forge.skills.validate import validate_skill

        rep = validate_skill(p.parent if p.name == "SKILL.md" else p, strict=args.strict)
        problems = rep.errors + [f"security: {s}" for s in rep.security]
        warnings = rep.warnings
    else:
        warnings = []
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            problems = [f"not valid JSON: {exc}"]
        else:
            if kind == "evidence":
                try:
                    load_evidence(p)
                    problems = []
                except EvidenceLoadError as exc:
                    problems = [str(exc)]
            elif kind == "scenario":
                from forge.evals.engine import validate_scenario

                problems = validate_scenario(data)
            else:
                problems = validate_named(data, "transcript-1.0.json")
    valid = not problems
    if out.json_mode:
        out.emit_json({"target": str(p), "kind": kind, "valid": valid, "problems": problems, "warnings": warnings})
    else:
        out.line(f"{out.status('PASS' if valid else 'FAIL')} {p} ({kind})")
        for pr in problems:
            out.line(f"  error: {pr}")
        for w in warnings:
            out.line(f"  warning: {w}")
    return ExitCode.OK if valid else ExitCode.FAIL


def cmd_note(args: argparse.Namespace, out: Out) -> int:
    p = Path(args.evidence)
    if not p.is_file():
        raise UsageError(f"evidence file does not exist: {p}")
    try:
        record = load_evidence(p)
    except EvidenceLoadError as exc:
        err(str(exc))
        return ExitCode.ERROR
    ev = Evidence("note")
    ev.claim(args.basis, args.text, source=args.source, refs=args.ref or None)
    claim = redact_obj(ev.claims[0])[0]
    record["claims"].append(claim)
    record["redaction"]["count"] += 0
    try:
        write_evidence(record, p)
    except (OSError, ValueError) as exc:
        err(f"could not update evidence: {exc}")
        return ExitCode.ERROR
    if out.json_mode:
        out.emit_json({"evidence": str(p), "claim": claim})
    else:
        out.line(f"recorded {args.source} {args.basis}: {claim['text']}")
        out.line("note: this statement is shown as unverified in reports unless forge itself checked it")
    return ExitCode.OK


def cmd_report(args: argparse.Namespace, out: Out) -> int:
    paths: list[Path] = []
    for item in args.evidence:
        p = Path(item)
        if not p.exists():
            raise UsageError(f"path does not exist: {p}")
        paths += sorted(p.glob("*.json")) if p.is_dir() else [p]
    if not paths:
        raise UsageError("no evidence files given")
    records, problems = [], []
    for p in paths:
        try:
            records.append(load_evidence(p))
        except EvidenceLoadError as exc:
            problems.append(str(exc))
    for pr in problems:
        warn(pr)
    if not records:
        err("no valid evidence records")
        return ExitCode.ERROR
    verdict = None
    if args.release:
        cfg = _load_config(Path(args.project or ".").expanduser())
        sources = []
        if args.require:
            reqs = [r.strip() for r in args.require.split(",") if r.strip()]
            sources.append("--require")
        elif cfg.require:
            reqs = cfg.require
            sources.append(f"{cfg.source}: release.require")
        else:
            reqs = list(DEFAULT_REQUIREMENTS)
        if args.block_on:
            block_on = args.block_on
            sources.append("--block-on")
        elif cfg.block_on:
            block_on = cfg.block_on
            sources.append(f"{cfg.source}: release.block_on")
        else:
            block_on = "high"
        try:
            verdict = release_verdict(records, reqs, block_on=block_on, policy_source=", ".join(sources) or "defaults")
        except ValueError as exc:
            raise UsageError(str(exc)) from exc
    fmt = "json" if out.json_mode else args.format
    if fmt == "md":
        text = render_markdown(records, verdict)
    elif fmt == "text":
        text = render_text(records, verdict)
    elif fmt == "junit":
        text = render_junit(records, verdict)
    elif fmt == "sarif":
        text = render_sarif(records)
    elif fmt == "github":
        text = render_github(records, verdict)
    else:
        text = json.dumps(
            {
                "records": [r["run_id"] for r in records],
                "verdict": verdict,
                "invalid_inputs": problems,
                "statuses": {r["run_id"]: {"operation": r["operation"], "status": r["status"]} for r in records},
            },
            indent=2,
            ensure_ascii=False,
        )
    if fmt in ("md", "text"):
        text = printable(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"report written: {args.out}", file=sys.stderr)
    else:
        print(text)
    if verdict:
        return {"READY": ExitCode.OK, "NOT_READY": ExitCode.FAIL, "INCONCLUSIVE": ExitCode.INCONCLUSIVE}[
            verdict["verdict"]
        ]
    return ExitCode.ERROR if problems else ExitCode.OK


def _skills_dir(args: argparse.Namespace) -> Path:
    from forge.skills.validate import default_skills_dir

    d = Path(args.dir).expanduser() if getattr(args, "dir", None) else default_skills_dir()
    if not d.is_dir():
        raise UsageError(f"skills directory not found: {d}")
    return d


def cmd_skills_list(args: argparse.Namespace, out: Out) -> int:
    from forge.skills.validate import validate_tree

    reports = validate_tree(_skills_dir(args))
    items = [{"name": r.name, "description": r.description, "ok": r.ok, "files": len(r.files)} for r in reports]
    if out.json_mode:
        out.emit_json({"skills": items})
    else:
        for r in reports:
            out.line(f"{out.status('PASS' if r.ok else 'FAIL')} {r.name or r.path}")
            out.line(f"      {(r.description or '')[:150]}")
        out.line(f"{len(items)} skill(s)")
    return ExitCode.OK


def cmd_skills_validate(args: argparse.Namespace, out: Out) -> int:
    from forge.skills.validate import validate_tree

    d = _skills_dir(args)
    reports = validate_tree(d, strict=args.strict)
    if not reports:
        err(f"no skills (directories containing SKILL.md) found under {d}")
        return ExitCode.FAIL
    if out.json_mode:
        out.emit_json({"skills": [r.to_dict() for r in reports], "ok": all(r.ok for r in reports)})
    else:
        for r in reports:
            out.line(
                f"{out.status('PASS' if r.ok else 'FAIL')} {r.name or r.path}  ({len(r.files)} files, {r.body_lines} body lines)"
            )
            for e in r.errors:
                out.line(f"    error: {e}")
            for s in r.security:
                out.line(out.c(f"    security: {s}", "high"))
            for w in r.warnings:
                out.line(f"    warning: {w}")
    return ExitCode.OK if all(r.ok for r in reports) else ExitCode.FAIL


def cmd_skills_export(args: argparse.Namespace, out: Out) -> int:
    from forge.paths import PathPolicyError
    from forge.skills.export import AGENTS, ExportError, export_skills

    agents = list(AGENTS) if args.agent == "all" else [a.strip() for a in args.agent.split(",")]
    dest = None if args.scope == "user" else Path(args.dest or ".").expanduser().resolve()
    results = []
    code = ExitCode.OK
    for agent in agents:
        try:
            res = export_skills(
                _skills_dir(args),
                agent,
                scope=args.scope,
                dest=dest,
                names=args.skill or None,
                dry_run=args.dry_run,
                force=args.force,
            )
        except (ExportError, PathPolicyError) as exc:
            err(str(exc))
            return ExitCode.BLOCKED if isinstance(exc, PathPolicyError) else ExitCode.FAIL
        results.append(res)
        if any(r["action"] in ("conflict", "refused") for r in res["results"]):
            code = ExitCode.FAIL
    if out.json_mode:
        out.emit_json({"exports": results})
    else:
        for res in results:
            out.heading(f"{res['agent']} → {res['target']}{' (dry run)' if res['dry_run'] else ''}")
            for r in res["results"]:
                out.line(f"  {r['action']:<11} {r['skill']}" + (f" — {r['reason']}" if r.get("reason") else ""))
            for n in res["notes"]:
                out.line(f"  note: {n}")
            out.line(f"  docs: {res['doc']}")
    return code


def _evals_dir(args: argparse.Namespace) -> Path:
    from forge.evals.engine import default_evals_dir

    d = Path(args.dir).expanduser() if getattr(args, "dir", None) else default_evals_dir()
    if not (d / "scenarios").is_dir():
        raise UsageError(f"no scenarios directory under {d}")
    return d


def _known_skills() -> set[str]:
    from forge.skills.validate import default_skills_dir, find_skill_dirs

    return {p.name for p in find_skill_dirs(default_skills_dir())}


def cmd_eval(args: argparse.Namespace, out: Out) -> int:
    from forge.evals.engine import (
        ScenarioError,
        grade_transcript,
        load_json,
        load_scenarios,
        run_deterministic,
        validate_scenario,
    )

    d = _evals_dir(args)
    try:
        scenarios = load_scenarios(d)
    except ScenarioError as exc:
        err(str(exc))
        return ExitCode.ERROR
    selected = [
        (p, s) for p, s in scenarios if not args.scenario or (isinstance(s, dict) and s.get("id") in args.scenario)
    ]
    if args.scenario and not selected:
        raise UsageError(f"scenario(s) not found: {', '.join(args.scenario)}")
    if args.eval_cmd == "list":
        rows = [
            {"id": s.get("id"), "skill": s.get("skill"), "title": s.get("title"), "severity": s.get("severity")}
            for _, s in selected
            if isinstance(s, dict)
        ]
        if out.json_mode:
            out.emit_json({"scenarios": rows})
        else:
            for r in rows:
                out.line(f"{r['id']:<34} {r['skill']:<26} {r['severity']:<8} {r['title']}")
        return ExitCode.OK
    if args.eval_cmd == "validate":
        known = _known_skills()
        results = {str(p.name): validate_scenario(s, d, known) for p, s in selected}
        transcripts = sorted((d / "transcripts").glob("*.json")) if (d / "transcripts").is_dir() else []
        for t in transcripts:
            try:
                results[f"transcripts/{t.name}"] = validate_named(load_json(t), "transcript-1.0.json")
            except ScenarioError as exc:
                results[f"transcripts/{t.name}"] = [str(exc)]
        ok = all(not v for v in results.values())
        if out.json_mode:
            out.emit_json({"ok": ok, "results": results})
        else:
            for name, probs in results.items():
                out.line(f"{out.status('PASS' if not probs else 'FAIL')} {name}")
                for pr in probs:
                    out.line(f"    {pr}")
        return ExitCode.OK if ok else ExitCode.FAIL
    if args.eval_cmd == "run":
        ev = Evidence("eval-run", command_line=sys.argv[1:])
        known = _known_skills()
        for p, s in selected:
            probs = validate_scenario(s, d, known)
            if probs:
                ev.check(
                    str(s.get("id", p.name)),
                    f"scenario {p.name}",
                    Status.ERROR,
                    "invalid scenario: " + "; ".join(probs[:3]),
                    kind="eval",
                )
                continue
            if not out.json_mode:
                out.line(f"running {s['id']} …")
            r = run_deterministic(s, d, timeout=args.timeout)
            for c in r.get("checks", []):
                ev.check(
                    f"{s['id']}/{c['id']}",
                    f"{s['id']}: {c.get('description', c['id'])}",
                    Status(c["status"]),
                    c.get("detail", ""),
                    kind="eval",
                )
            if not r.get("checks"):
                ev.check(s["id"], f"{s['id']}: setup", Status(r["status"]), r.get("detail", ""), kind="eval")
        ev.limitations += [
            "Deterministic checks verify forge's tools on fixtures; they do not show that any agent follows the skills.",
        ]
        if not out.json_mode:
            _print_checks(out, ev.checks)
            out.line(f"overall: {out.status(ev.status.value)}")
        return _finish(args, out, ev, payload={"checks": ev.checks})
    # grade
    if not args.transcript:
        raise UsageError("eval grade requires --transcript FILE")
    try:
        transcript = load_json(Path(args.transcript))
    except ScenarioError as exc:
        err(str(exc))
        return ExitCode.ERROR
    sid = (
        args.scenario[0] if args.scenario else (transcript.get("scenario_id") if isinstance(transcript, dict) else None)
    )
    scen = next((s for _, s in scenarios if isinstance(s, dict) and s.get("id") == sid), None)
    if scen is None:
        raise UsageError(f"scenario {sid!r} not found")
    try:
        g = grade_transcript(scen, transcript)
    except ScenarioError as exc:
        err(str(exc))
        return ExitCode.FAIL
    ev = Evidence("eval-grade", command_line=sys.argv[1:])
    for c in g["criteria"]:
        ev.check(c["id"], f"[{c['severity']}] {c['description']}", Status(c["status"]), c["detail"], kind="behavioral")
    ev.limitations += g["limitations"]
    ev.data = {"scenario": g["scenario"], "agent": g["agent"], "provenance": g["provenance"]}
    if not out.json_mode:
        out.heading(f"grade {g['scenario']} — agent {g['agent'].get('name')} ({g['provenance']})")
        _print_checks(out, ev.checks)
        for lim in g["limitations"]:
            out.line(f"  limitation: {lim}")
        out.line(f"overall: {out.status(ev.status.value)}")
    return _finish(args, out, ev, payload=g)


# --------------------------------------------------------------------------- ask / chat


def _chat_session(args: argparse.Namespace, need_provider: bool) -> Any:
    from forge.chat import ChatSession, ProviderError, resolve_provider
    from forge.chat.session import evidence_summary

    root = _root(args.path)
    provider = None
    try:
        provider = resolve_provider(args.provider, args.model, args.base_url)
    except ProviderError:
        if need_provider or args.provider:
            raise
    session = ChatSession(root, provider, budget_chars=args.max_context * 1024)
    if args.evidence:
        text, problems = evidence_summary([Path(e).expanduser() for e in args.evidence])
        for p in problems:
            warn(f"evidence skipped: {p}")
        session.evidence_text = text
    for name in args.file or []:
        if not session.pin(name):
            raise UsageError(f"file not found in the repository (or not readable for chat): {name}")
    return session


def _stream_printer(out: Out) -> Any:
    def on_text(chunk: str) -> None:
        out.stream.write(printable(chunk))
        out.stream.flush()

    return on_text


def _sources_line(sel: Any) -> str:
    if not sel.snippets:
        return "sources: none (answer is not based on repository files)"
    names = ", ".join(sel.paths[:8]) + (f" and {len(sel.paths) - 8} more" if len(sel.paths) > 8 else "")
    red = f"; {sel.redactions} secret(s) redacted before sending" if sel.redactions else ""
    return f"sources: {names}{red}"


def cmd_ask(args: argparse.Namespace, out: Out) -> int:
    from forge.chat import ProviderError

    question = " ".join(args.question).strip()
    if not question:
        raise UsageError('ask needs a question, e.g. forgecheck ask "where is the login handled?"')
    try:
        session = _chat_session(args, need_provider=not args.dry_run)
    except ProviderError as exc:
        err(str(exc))
        return ExitCode.ERROR
    if args.dry_run:
        sel, content = session.prepare(question)
        payload = {
            "provider": session.provider.describe() if session.provider else None,
            "files": [{"path": s.path, "chars": len(s.text), "whole": s.whole} for s in sel.snippets],
            "redactions": sel.redactions,
            "system": session.system,
            "message": content,
        }
        if out.json_mode:
            out.emit_json(payload)
        else:
            out.line(f"dry run: nothing was sent. Provider: {payload['provider'] or 'none configured'}")
            out.line(f"would send {len(session.system) + len(content):,} characters, including these files:")
            for f in payload["files"]:
                out.line(f"  {f['path']} ({f['chars']:,} chars, {'whole file' if f['whole'] else 'excerpts'})")
            if sel.redactions:
                out.line(f"  {sel.redactions} secret value(s) would be redacted")
        return ExitCode.OK
    try:
        turn = session.ask(question, None if out.json_mode else _stream_printer(out))
    except ProviderError as exc:
        if not out.json_mode:
            out.line()
        err(str(exc))
        return ExitCode.ERROR
    if out.json_mode:
        out.emit_json(
            {
                "provider": session.provider.describe(),
                "question": question,
                "answer": turn.reply.text,
                "stop_reason": turn.reply.stop_reason,
                "sources": turn.selection.paths,
                "redactions": turn.selection.redactions,
            }
        )
    else:
        out.line()
        print(_sources_line(turn.selection), file=sys.stderr)
    return ExitCode.OK


CHAT_HELP = """commands:
  /add PATH     always include this file (repeatable)
  /drop PATH    stop always including a file
  /files        list files sent with the last answer and pinned files
  /clear        forget the conversation so far
  /help         show this help
  /exit         leave (or press Ctrl+D / Ctrl+Z then Enter on Windows)
anything else is a question about the repository."""


def _chat_window(args: argparse.Namespace, out: Out, session: Any) -> int:
    from forge.chat.web import ChatServer, open_window

    try:
        server = ChatServer(session, port=args.port)
    except OSError as exc:
        raise UsageError(f"could not start the chat window on port {args.port}: {exc}") from exc
    provider = session.provider.describe() if session.provider else "choose an AI provider in the window"
    out.heading(f"Forge chat  [{provider}]")
    opened = False if args.no_browser else open_window(server.url)
    out.line(
        "Chat window opened in your browser. If it did not appear, open:"
        if opened
        else "Open this link in your browser:"
    )
    out.line(f"  {server.url}")
    out.line("The window works only on this computer. Press Ctrl+C here to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        out.line("chat stopped")
    finally:
        server.close()
    return ExitCode.OK


def cmd_chat(args: argparse.Namespace, out: Out) -> int:
    from forge.chat import ProviderError

    window = not args.terminal and (args.no_browser or sys.stdin.isatty())
    try:
        # The window has its own setup screen, so it can start before a provider is chosen.
        session = _chat_session(args, need_provider=not window)
    except ProviderError as exc:
        err(str(exc))
        return ExitCode.ERROR
    if window:
        return _chat_window(args, out, session)
    out.heading(f"Forge chat  [{session.provider.describe()}]")
    out.line(
        f"Each question sends up to {args.max_context} KB of the most relevant files to {session.provider.name}. "
        "Secrets are redacted; .env files and keys are never read."
    )
    out.line("Type a question, /help for commands, /exit to leave.")
    last = None
    while True:
        try:
            line = input("\nyou> ").strip()
        except EOFError:
            out.line()
            return ExitCode.OK
        if not line:
            continue
        cmd, _, arg = line.partition(" ")
        cmd_l = cmd.lower()
        if cmd_l in ("/exit", "/quit", "exit", "quit"):
            return ExitCode.OK
        if cmd_l == "/help":
            out.line(CHAT_HELP)
            continue
        if cmd_l == "/clear":
            session.clear()
            out.line("conversation cleared")
            continue
        if cmd_l == "/add":
            rel = session.pin(arg) if arg else None
            out.line(f"pinned {rel}" if rel else f"not found (or not readable for chat): {arg or '(no path)'}")
            continue
        if cmd_l == "/drop":
            rel = session.unpin(arg) if arg else None
            out.line(f"unpinned {rel}" if rel else f"not pinned: {arg or '(no path)'}")
            continue
        if cmd_l == "/files":
            out.line("pinned: " + (", ".join(session.pinned) or "none"))
            out.line(_sources_line(last.selection) if last else "no question asked yet")
            continue
        if cmd_l.startswith("/"):
            out.line(f"unknown command {cmd}; type /help")
            continue
        out.line()
        out.line(out.c("forge>", "bold"))
        try:
            last = session.ask(line, _stream_printer(out))
        except ProviderError as exc:
            out.line()
            err(str(exc))
            continue
        out.line()
        out.line(out.c(_sources_line(last.selection), "info"))


# --------------------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", help="machine-readable JSON on stdout")
    common.add_argument("--no-color", action="store_true", help="disable ANSI colour")
    evid = argparse.ArgumentParser(add_help=False)
    evid.add_argument("--evidence-out", metavar="FILE", help="write a schema-valid evidence record to FILE")

    p = argparse.ArgumentParser(
        prog="forgecheck",
        description="Evidence-driven engineering toolkit for AI coding agents.",
        epilog=(
            "New here? Try: forgecheck doctor, then forgecheck demo create B, then forgecheck verify api-regression --execute.\n"
            "Exit codes: 0 ok/PASS, 1 FAIL, 2 usage, 3 ERROR, 4 INCONCLUSIVE/NOT_RUN, 5 blocked by policy.\n"
            "Docs: https://github.com/sajjadhaider1016-dot/project-forge/blob/main/docs/GETTING-STARTED.md"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--version", action="version", version=f"forgecheck {__version__}")
    sub = p.add_subparsers(dest="command", metavar="COMMAND")

    sub.add_parser("version", parents=[common], help="show versions")
    sub.add_parser("doctor", parents=[common, evid], help="check the local environment")

    sp = sub.add_parser("inspect", parents=[common, evid], help="inspect a repository (read-only)")
    sp.add_argument("path", nargs="?", default=".")
    sp.add_argument("--max-files", type=_positive_int, default=20000)

    sp = sub.add_parser(
        "verify",
        parents=[common, evid],
        help="plan or run test/build/lint checks",
        description="Without --execute this only plans (exit 4). Use --cmd -- ARGV to run one explicit command.",
    )
    sp.add_argument("path", nargs="?", default=".")
    sp.add_argument(
        "--check",
        action="append",
        choices=["test", "build", "lint", "typecheck", "format", "audit", "package"],
        help="kinds to run (repeatable; default test, build, lint, typecheck)",
    )
    sp.add_argument("--execute", action="store_true", help="actually run the discovered commands")
    sp.add_argument(
        "--allow-repo-scripts",
        action="store_true",
        help="allow commands defined by repository files (npm scripts, Makefile)",
    )
    sp.add_argument("--allow-install", action="store_true", help="permit dependency-installation commands in --cmd")
    sp.add_argument(
        "--baseline",
        metavar="REF",
        help="also run the executed test commands on a snapshot of REF (e.g. HEAD, main) and report which "
        "failures are new versus pre-existing",
    )
    sp.add_argument("--timeout", type=_positive_float, default=DEFAULT_TIMEOUT_S, help="per-command timeout in seconds")
    sp.add_argument("--kind", help="label for --cmd (e.g. test)")
    sp.add_argument("--cmd", action="store_true", help="run exactly the argv that follows: --cmd -- PROGRAM ARGS...")

    for name, helptext in (
        ("diff", "summarise uncommitted or ref-based changes"),
        ("review", "heuristic review of a change set"),
    ):
        sp = sub.add_parser(name, parents=[common, evid], help=helptext)
        sp.add_argument("path", nargs="?", default=".")
        sp.add_argument("--base", help="git ref to compare the working tree against (default HEAD)")
        sp.add_argument("--staged", action="store_true", help="only staged changes")

    sp = sub.add_parser("scan", help="scanners")
    scan_sub = sp.add_subparsers(dest="scan_kind", metavar="KIND", required=True)
    ss = scan_sub.add_parser("secrets", parents=[common, evid], help="pattern-based secret scan")
    ss.add_argument("path", nargs="?", default=".")

    sp = sub.add_parser("redact", parents=[common], help="redact secrets from a file or stdin")
    sp.add_argument("file", nargs="?", default="-")

    sp = sub.add_parser("tests", help="test result utilities")
    tsub = sp.add_subparsers(dest="tests_cmd", metavar="ACTION", required=True)
    tc = tsub.add_parser("collect", parents=[common, evid], help="normalise JUnit XML / TAP / runner output")
    tc.add_argument("files", nargs="+")

    sp = sub.add_parser("probe", help="network probes (only against targets you name)")
    psub = sp.add_subparsers(dest="probe_kind", metavar="KIND", required=True)
    ph = psub.add_parser("http", parents=[common, evid], help="verify an HTTP(S) endpoint")
    ph.add_argument("url")
    ph.add_argument("--expect-status", help="comma-separated acceptable codes (default 200-399)")
    ph.add_argument("--contains", help="text that must appear in the body")
    ph.add_argument("--head", action="store_true", help="use HEAD instead of GET")
    ph.add_argument("--no-follow", action="store_true", help="do not follow redirects")
    ph.add_argument(
        "--expect-header",
        action="append",
        metavar="NAME[=TEXT]",
        help="header that must be present (and contain TEXT); repeatable. Only match results are recorded",
    )
    ph.add_argument("--expect-final-url", metavar="URL", help="URL the request must end at after redirects")
    ph.add_argument("--timeout", type=_positive_float, default=10.0)
    pd = psub.add_parser("dns", parents=[common, evid], help="resolve a host name")
    pd.add_argument("host")
    pd.add_argument("--timeout", type=_positive_float, default=5.0)
    pt = psub.add_parser("tls", parents=[common, evid], help="inspect a TLS certificate")
    pt.add_argument("host", help="host or host:port")
    pt.add_argument("--timeout", type=_positive_float, default=10.0)
    pt.add_argument("--warn-days", type=_non_negative_int, default=21, help="FAIL if the certificate expires sooner")

    sp = sub.add_parser("validate", parents=[common], help="validate an evidence/scenario/transcript file or a skill")
    sp.add_argument("target")
    sp.add_argument("--kind", choices=["evidence", "scenario", "transcript", "skill"])
    sp.add_argument("--strict", action="store_true", help="skills: apply Forge's stricter rules")

    sp = sub.add_parser(
        "compare", parents=[common, evid], help="separate new test failures from pre-existing ones (two evidence files)"
    )
    sp.add_argument("baseline", help="evidence file from the baseline run (e.g. main branch)")
    sp.add_argument("current", help="evidence file from the run with your change")

    sp = sub.add_parser("demo", help="create a practice repository from a bundled scenario")
    dsub = sp.add_subparsers(dest="demo_cmd", required=True)
    dsub.add_parser("list", parents=[common], help="list available demos")
    dp = dsub.add_parser("create", parents=[common], help="copy a demo repository into DIRECTORY")
    dp.add_argument("id", help="scenario id or its letter, e.g. B or B-api-regression")
    dp.add_argument("dest", nargs="?", help="parent directory (default: current directory)")

    sp = sub.add_parser("bench", help="outcome benchmark: run agents on tasks with hidden acceptance tests")
    bsub = sp.add_subparsers(dest="bench_cmd", required=True)
    bdir = argparse.ArgumentParser(add_help=False)
    bdir.add_argument("--bench-dir", help="benchmark directory (default: bundled tasks)")
    bsub.add_parser("list", parents=[common, bdir], help="list tasks")
    bsub.add_parser("validate", parents=[common, bdir], help="validate task definitions")
    bs = bsub.add_parser(
        "selftest", parents=[common, bdir], help="check that each task's start fails and its reference passes"
    )
    bs.add_argument("--task", action="append", help="only this task (repeatable)")
    bp = bsub.add_parser("prepare", parents=[common, bdir], help="create a task repository for a manual agent run")
    bp.add_argument("task")
    bp.add_argument("dest", help="new or empty directory")
    bp.add_argument("--with-forge", metavar="AGENT_TARGET", help="export Forge skills for this agent target first")
    bg = bsub.add_parser("grade", parents=[common, bdir], help="grade a prepared directory after an agent worked in it")
    bg.add_argument("workdir")
    bg.add_argument("--agent", required=True, help="agent name, e.g. claude-code, codex")
    bg.add_argument("--model", help="model name, if known")
    bg.add_argument("--notes", help="free-text notes stored with the result")
    bg.add_argument("--out", help="write the result JSON to this file")
    br = bsub.add_parser("run", parents=[common, bdir], help="run an agent command on a task and grade it")
    br.add_argument("task")
    br.add_argument("--agent", required=True, help="agent name recorded in results")
    br.add_argument("--model", help="model name recorded in results")
    br.add_argument("--with-forge", metavar="AGENT_TARGET", help="export Forge skills for this agent target first")
    br.add_argument("--repeat", type=int, default=1, choices=range(1, 51), metavar="N", help="runs (1-50)")
    br.add_argument("--timeout", type=_positive_float, default=1800, help="seconds per agent run (default 1800)")
    br.add_argument("--results-dir", help="write one result JSON per run here")
    br.add_argument("--execute", action="store_true", help="actually run the agent (default: dry run)")
    br.add_argument(
        "--agent-cmd",
        action="store_true",
        help="everything after this (after an optional --) is the agent command; {prompt}, {prompt_file}, {workdir} are substituted",
    )
    bm = bsub.add_parser("summarize", parents=[common], help="compare agent results by task and condition")
    bm.add_argument("results", nargs="+", help="result files or directories")

    sp = sub.add_parser("note", parents=[common], help="append an explicitly-labelled claim to an evidence file")
    sp.add_argument("evidence")
    sp.add_argument("--basis", required=True, choices=CLAIM_BASES)
    sp.add_argument("--text", required=True)
    sp.add_argument("--source", choices=["agent", "user"], default="agent")
    sp.add_argument("--ref", action="append", help="supporting reference (file:line, URL, run id)")

    sp = sub.add_parser(
        "report", parents=[common], help="render evidence as Markdown/text/JSON; optional release verdict"
    )
    sp.add_argument("evidence", nargs="+", help="evidence files or directories")
    sp.add_argument(
        "--format",
        choices=["md", "text", "json", "junit", "sarif", "github"],
        default="md",
        help="md, text, json; junit (XML for CI test views), sarif (code scanning), github (workflow annotations)",
    )
    sp.add_argument("--release", action="store_true", help="compute READY / NOT_READY / INCONCLUSIVE")
    sp.add_argument(
        "--require",
        help=f"comma-separated requirements (default: config, else {','.join(DEFAULT_REQUIREMENTS)})",
    )
    sp.add_argument(
        "--block-on",
        choices=["critical", "high", "medium", "low"],
        help="lowest finding severity that blocks a release (default: config, else high)",
    )
    sp.add_argument("--project", help="project directory whose forge.toml / [tool.forge] applies (default: .)")
    sp.add_argument("--out", help="write to file instead of stdout")

    sp = sub.add_parser("skills", help="list, validate and export skills")
    ksub = sp.add_subparsers(dest="skills_cmd", metavar="ACTION", required=True)
    kl = ksub.add_parser("list", parents=[common])
    kl.add_argument("--dir")
    kv = ksub.add_parser("validate", parents=[common])
    kv.add_argument("--dir")
    kv.add_argument("--strict", action="store_true")
    ke = ksub.add_parser("export", parents=[common], help="copy skills into an agent's skills directory")
    ke.add_argument(
        "--agent",
        required=True,
        help="claude-code, codex, gemini-cli, cursor, github-copilot, windsurf, universal, all (comma-separated)",
    )
    ke.add_argument("--scope", choices=["project", "user"], default="project")
    ke.add_argument("--dest", help="project directory (default: current directory)")
    ke.add_argument("--skill", action="append", help="export only this skill (repeatable)")
    ke.add_argument("--dir", help="source skills directory (default: bundled)")
    ke.add_argument("--dry-run", action="store_true")
    ke.add_argument(
        "--force", action="store_true", help="replace differing copies (old copy is backed up, never deleted)"
    )

    chatopts = argparse.ArgumentParser(add_help=False)
    chatopts.add_argument(
        "--provider",
        choices=["groq", "anthropic", "openai", "gemini", "ollama"],
        help="AI provider (default: from the API key that is set)",
    )
    chatopts.add_argument(
        "--model",
        help="model name (default: chosen for groq, claude-opus-5-5 for anthropic, gemini-flash-latest for gemini)",
    )
    chatopts.add_argument("--base-url", help="API base URL, e.g. an OpenAI-compatible or local server")
    chatopts.add_argument("--file", action="append", metavar="PATH", help="always include this file (repeatable)")
    chatopts.add_argument(
        "--evidence", action="append", metavar="FILE", help="Forge evidence file or directory to include (repeatable)"
    )
    chatopts.add_argument(
        "--max-context",
        type=_positive_int,
        default=60,
        metavar="KB",
        help="most file text to send per question (default 60)",
    )

    sp = sub.add_parser(
        "ask",
        parents=[common, chatopts],
        help="ask one question about a repository's code (uses your AI provider)",
        description="Answer a question about the code in --path using an AI provider you configure. "
        "Only the most relevant files are sent; secrets are redacted and .env/key files are never read.",
    )
    sp.add_argument("question", nargs="+", help="the question (quote it)")
    sp.add_argument("--path", "-C", default=".", help="repository directory (default: current directory)")
    sp.add_argument("--dry-run", action="store_true", help="show what would be sent, without calling the provider")

    sp = sub.add_parser(
        "chat",
        parents=[common, chatopts],
        help="chat about a repository's code in a chat window (uses your AI provider)",
        description="Opens a chat window in your browser for a conversation about the code in PATH. "
        "The window is served from this computer only. Use --terminal to chat in the terminal instead.",
    )
    sp.add_argument("path", nargs="?", default=".")
    sp.add_argument("--terminal", action="store_true", help="chat in the terminal instead of a window")
    sp.add_argument("--no-browser", action="store_true", help="start the window server but only print its link")
    sp.add_argument(
        "--port", type=_non_negative_int, default=0, help="port for the chat window (default: any free port)"
    )

    sp = sub.add_parser("eval", help="evaluation scenarios")
    esub = sp.add_subparsers(dest="eval_cmd", metavar="ACTION", required=True)
    for name in ("list", "validate", "run", "grade"):
        e = esub.add_parser(name, parents=[common, evid] if name in ("run", "grade") else [common])
        e.add_argument("--dir", help="evals directory (default: bundled)")
        e.add_argument("--scenario", action="append", help="scenario id (repeatable)")
        if name == "run":
            e.add_argument("--timeout", type=_positive_float, default=300)
        if name == "grade":
            e.add_argument("--transcript", help="recorded transcript JSON")
    return p


HANDLERS = {
    "version": cmd_version,
    "doctor": cmd_doctor,
    "inspect": cmd_inspect,
    "verify": cmd_verify,
    "diff": cmd_diff,
    "review": cmd_review,
    "redact": cmd_redact,
    "validate": cmd_validate,
    "note": cmd_note,
    "report": cmd_report,
    "probe": cmd_probe,
    "eval": cmd_eval,
    "compare": cmd_compare,
    "demo": cmd_demo,
    "bench": cmd_bench,
    "ask": cmd_ask,
    "chat": cmd_chat,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw = list(sys.argv[1:] if argv is None else argv)
    # `forgecheck verify ... --cmd -- PROGRAM ARGS...`: everything after --cmd is the command, verbatim.
    cmd_tail: list[str] | None = None
    if "--cmd" in raw and "verify" in raw[: raw.index("--cmd")]:
        i = raw.index("--cmd")
        cmd_tail = raw[i + 1 :]
        if cmd_tail[:1] == ["--"]:
            cmd_tail = cmd_tail[1:]
        raw = [*raw[:i], "--cmd"]
    # `forgecheck bench run TASK ... --agent-cmd -- PROGRAM ARGS...`: same convention for the agent command.
    agent_tail: list[str] | None = None
    if "--agent-cmd" in raw and "bench" in raw[: raw.index("--agent-cmd")]:
        i = raw.index("--agent-cmd")
        agent_tail = raw[i + 1 :]
        if agent_tail[:1] == ["--"]:
            agent_tail = agent_tail[1:]
        raw = [*raw[:i], "--agent-cmd"]
    try:
        args = parser.parse_args(raw)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else ExitCode.USAGE
    if getattr(args, "cmd", None) is not None and args.command == "verify":
        args.cmd = cmd_tail if args.cmd else None
    if args.command == "bench" and getattr(args, "bench_cmd", None) == "run":
        args.agent_cmd = agent_tail if args.agent_cmd else None
    if not args.command:
        parser.print_help()
        return ExitCode.USAGE
    out = Out(json_mode=getattr(args, "json", False), color=False if getattr(args, "no_color", False) else None)
    try:
        if args.command == "scan":
            return cmd_scan_secrets(args, out)
        if args.command == "tests":
            return cmd_tests_collect(args, out)
        if args.command == "skills":
            return {"list": cmd_skills_list, "validate": cmd_skills_validate, "export": cmd_skills_export}[
                args.skills_cmd
            ](args, out)
        return HANDLERS[args.command](args, out)
    except UsageError as exc:
        err(str(exc))
        return ExitCode.USAGE
    except KeyboardInterrupt:
        err("interrupted")
        return 130
    except BrokenPipeError:
        # The reader (e.g. `| head`) closed stdout early; silence the flush at exit.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        return 141  # 128 + SIGPIPE, the conventional status for a closed pipe
    except PermissionError as exc:
        err(f"permission denied: {exc.filename or exc}")
        return ExitCode.ERROR
    except OSError as exc:
        err(f"{type(exc).__name__}: {exc}")
        return ExitCode.ERROR


if __name__ == "__main__":
    raise SystemExit(main())
