"""Report generation (Markdown, text, JSON) and the evidence-based release verdict.

Reports are reproducible: output depends only on the input evidence (no
generation timestamp, stable ordering).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from forge import __version__
from forge.output import printable
from forge.states import Status, aggregate_status

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
DEFAULT_REQUIREMENTS = ("test", "secrets", "review")
KNOWN_REQUIREMENTS = (
    "test",
    "build",
    "lint",
    "typecheck",
    "format",
    "audit",
    "package",
    "regression",
    "secrets",
    "review",
    "git-clean",
    "http",
    "dns",
    "tls",
)
# Uncommitted paths that do not count against git-clean: Forge's own evidence output.
_EVIDENCE_DIRS = (".forge/", ".forge-evidence/")


def _git_clean_state(ev: dict[str, Any]) -> tuple[str, str | None]:
    """State of the git-clean requirement from one inspect record, and a blocker if dirty."""
    git = (ev.get("data") or {}).get("git") if isinstance(ev.get("data"), dict) else None
    if not isinstance(git, dict) or not git.get("is_repo"):
        return Status.NOT_RUN.value, None
    changes = [
        c
        for c in git.get("changes") or []
        if isinstance(c, dict) and not str(c.get("path", "")).startswith(_EVIDENCE_DIRS)
    ]
    if git.get("changes_truncated") and not changes:
        return Status.INCONCLUSIVE.value, None
    if changes:
        sample = ", ".join(str(c.get("path")) for c in changes[:3])
        return Status.FAIL.value, f"inspect: working tree has {len(changes)} uncommitted change(s) ({sample})"
    return Status.PASS.value, None


_BASIS_TITLES = {
    "observed": "Observed facts",
    "user-provided": "User-provided information",
    "assumption": "Assumptions",
    "hypothesis": "Hypotheses",
    "action": "Actions performed",
    "test-result": "Test results (as reported)",
    "verified": "Claimed as verified",
    "uncertainty": "Remaining uncertainty",
}


def _md_escape(text: str) -> str:
    return printable(str(text)).replace("|", "\\|").replace("\n", " ")


def _sorted(evidence: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(evidence, key=lambda e: (e["timestamp"], e["run_id"]))


def release_verdict(
    evidence: list[dict[str, Any]],
    requirements: Iterable[str] = DEFAULT_REQUIREMENTS,
    *,
    block_on: str = "high",
    policy_source: str = "defaults",
) -> dict[str, Any]:
    """Compute READY / NOT_READY / INCONCLUSIVE purely from Forge-recorded checks and findings.

    Agent or user claims never contribute. Findings at ``block_on`` severity or worse block.
    """
    reqs = list(dict.fromkeys(requirements))
    if not reqs:
        raise ValueError("at least one requirement is needed; an empty gate would make any release READY")
    if block_on not in SEVERITY_ORDER or block_on == "info":
        raise ValueError("block_on must be one of critical, high, medium, low")
    unknown = [r for r in reqs if r not in KNOWN_REQUIREMENTS]
    if unknown:
        raise ValueError(f"unknown requirement(s): {', '.join(unknown)}; known: {', '.join(KNOWN_REQUIREMENTS)}")
    by_kind: dict[str, list[str]] = {}
    blockers: list[str] = []
    for ev in evidence:
        op = ev["operation"]
        for chk in ev["checks"]:
            kind = chk.get("kind") or op
            by_kind.setdefault(kind, []).append(chk["status"])
            if chk["status"] in (Status.FAIL, Status.ERROR):
                blockers.append(f"{op}: check '{chk['title']}' is {chk['status']}")
        if op == "scan-secrets":
            by_kind.setdefault("secrets", []).append(ev["status"])
        if op == "review":
            by_kind.setdefault("review", []).append(ev["status"])

        for f in ev["findings"]:
            if SEVERITY_ORDER[f["severity"]] <= SEVERITY_ORDER[block_on]:
                where = f"{f.get('file')}:{f.get('line')}" if f.get("file") else "change set"
                blockers.append(f"{op}: {f['severity']} finding '{f['title']}' at {where}")
        if ev["errors"]:
            blockers.append(f"{op}: forge recorded {len(ev['errors'])} error(s)")
    inspects = [ev for ev in evidence if ev["operation"] == "inspect"]
    if "git-clean" in reqs and inspects:
        # Only the most recent inspection describes the tree being released.
        latest = max(inspects, key=lambda e: (e["timestamp"], e["run_id"]))
        state, blocker = _git_clean_state(latest)
        by_kind["git-clean"] = [state]
        if blocker:
            blockers.append(blocker)
    requirement_states: dict[str, str] = {}
    gaps: list[str] = []
    for req in reqs:
        states = by_kind.get(req, [])
        # A secret scan with any finding, or a review with blocking findings, is FAIL and blocks.
        state = aggregate_status(states)
        requirement_states[req] = state.value
        if state in (Status.NOT_RUN, Status.INCONCLUSIVE):
            gaps.append(f"requirement '{req}' has no conclusive evidence ({state.value})")
        elif state in (Status.FAIL, Status.ERROR) and not any(req in b for b in blockers):
            blockers.append(f"requirement '{req}' is {state.value}")
    if blockers:
        verdict = "NOT_READY"
    elif gaps:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "READY"
    return {
        "verdict": verdict,
        "requirements": requirement_states,
        "blockers": sorted(set(blockers)),
        "gaps": gaps,
        "basis": "Computed only from checks and findings recorded by forge; agent claims are excluded.",
        "policy": {"require": reqs, "block_on": block_on, "source": policy_source},
    }


def render_markdown(evidence: list[dict[str, Any]], verdict: dict[str, Any] | None = None) -> str:
    evs = _sorted(evidence)
    lines: list[str] = ["# Forge Evidence Report", ""]
    lines.append(
        f"Rendered by forgecheck {__version__} from {len(evs)} evidence record(s). "
        "Sections are separated by who established each statement."
    )
    lines.append("")
    if verdict:
        lines += ["## Release verdict", "", f"**{verdict['verdict']}**", "", f"_{verdict['basis']}_", ""]
        pol = verdict.get("policy")
        if pol:
            lines += [
                f"Policy ({_md_escape(pol['source'])}): requires {', '.join(pol['require'])}; "
                f"findings of severity {pol['block_on']} or worse block.",
                "",
            ]
        lines += ["| Requirement | State |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in verdict["requirements"].items()]
        lines.append("")
        if verdict["blockers"]:
            lines += ["Blockers:", ""] + [f"- {_md_escape(b)}" for b in verdict["blockers"]] + [""]
        if verdict["gaps"]:
            lines += ["Unverified areas:", ""] + [f"- {_md_escape(g)}" for g in verdict["gaps"]] + [""]
    lines += ["## Runs", "", "| Operation | Status | Timestamp (UTC) | Run ID | Project |", "|---|---|---|---|---|"]
    for ev in evs:
        lines.append(
            f"| {ev['operation']} | {ev['status']} | {ev['timestamp']} | `{ev['run_id'][:12]}` | "
            f"{_md_escape(ev['project'].get('name', ''))} |"
        )
    lines.append("")
    lines += ["## Verified by Forge", "", "Checks below were executed or inspected by forge itself.", ""]
    any_checks = False
    for ev in evs:
        if not ev["checks"] and not ev["commands"]:
            continue
        any_checks = True
        lines.append(f"### {ev['operation']} (`{ev['run_id'][:12]}`)")
        lines.append("")
        if ev["checks"]:
            lines += ["| Status | Check | Detail |", "|---|---|---|"]
            for chk in ev["checks"]:
                lines.append(
                    f"| {chk['status']} | {_md_escape(chk['title'])} | {_md_escape(chk.get('detail', ''))[:300]} |"
                )
            lines.append("")
        executed = [c for c in ev["commands"] if c.get("exit_code") is not None or c.get("error")]
        if executed:
            lines += ["Commands executed:", ""]
            for cmd in executed:
                lines.append(
                    f"- `{' '.join(cmd['argv'])}` → exit {cmd.get('exit_code')}, "
                    f"{cmd.get('duration_s')} s, {cmd['status']}" + (f" — {cmd['error']}" if cmd.get("error") else "")
                )
            lines.append("")
        not_run = [c for c in ev["commands"] if c.get("exit_code") is None and not c.get("error")]
        if not_run:
            lines += ["Planned but **not executed**:", ""]
            lines += [
                f"- `{' '.join(c['argv'])}` ({c['status']}{'; ' + c['policy'] if c.get('policy') else ''})"
                for c in not_run
            ]
            lines.append("")
        if ev.get("tests"):
            t = ev["tests"]
            lines.append(
                f"Tests ({t['source']}): {t['status']} — total {t['total']}, passed {t['passed']}, failed {t['failed']}, "
                f"errors {t['errors']}, skipped {t['skipped']}"
            )
            lines.append("")
    if not any_checks:
        lines += ["_No checks were recorded. Nothing has been verified._", ""]
    findings = [(ev["operation"], f) for ev in evs for f in ev["findings"]]
    lines += ["## Findings", ""]
    if findings:
        lines += ["| Severity | Finding | Location | Evidence | Remediation |", "|---|---|---|---|---|"]
        for op, f in sorted(
            findings, key=lambda x: (SEVERITY_ORDER[x[1]["severity"]], x[1].get("file") or "", x[1].get("line") or 0)
        ):
            loc = f"{f.get('file')}:{f.get('line')}" if f.get("file") and f.get("line") else (f.get("file") or "—")
            lines.append(
                f"| {f['severity']} | {_md_escape(f['title'])} ({op}) | `{_md_escape(loc)}` | "
                f"{_md_escape(f.get('evidence', ''))[:160]} | {_md_escape(f.get('remediation', ''))[:200]} |"
            )
    else:
        lines.append("_No findings recorded. This does not mean no issues exist._")
    lines.append("")
    claims = [(ev["operation"], c) for ev in evs for c in ev["claims"]]
    agent_claims = [x for x in claims if x[1]["source"] != "forge"]
    forge_claims = [x for x in claims if x[1]["source"] == "forge"]
    if forge_claims:
        lines += ["## Facts recorded by Forge", ""]
        lines += [f"- ({c['basis']}) {_md_escape(c['text'])}" for _, c in forge_claims]
        lines.append("")
    lines += ["## Agent- and user-reported statements (not verified by Forge)", ""]
    if agent_claims:
        for basis, title in _BASIS_TITLES.items():
            group = [c for _, c in agent_claims if c["basis"] == basis]
            if group:
                lines.append(f"**{title}**")
                lines.append("")
                lines += [f"- [{c['source']}] {_md_escape(c['text'])}" for c in group]
                lines.append("")
    else:
        lines += ["_None recorded._", ""]
    warnings = sorted({w for ev in evs for w in ev["warnings"]})
    errors = sorted({e for ev in evs for e in ev["errors"]})
    if warnings or errors:
        lines += ["## Warnings and errors", ""]
        lines += [f"- ERROR: {_md_escape(e)}" for e in errors]
        lines += [f"- warning: {_md_escape(w)}" for w in warnings]
        lines.append("")
    limitations = sorted({lim for ev in evs for lim in ev["limitations"]})
    lines += ["## Limitations", ""] + [f"- {_md_escape(x)}" for x in limitations]
    redactions = sum(ev["redaction"]["count"] for ev in evs)
    lines += ["", f"_Redaction applied; {redactions} value(s) withheld._", ""]
    return "\n".join(lines)


def render_text(evidence: list[dict[str, Any]], verdict: dict[str, Any] | None = None) -> str:
    out: list[str] = []
    for ev in _sorted(evidence):
        out.append(f"{ev['operation']}: {ev['status']} ({ev['timestamp']}, run {ev['run_id'][:12]})")
        for chk in ev["checks"]:
            out.append(f"  [{chk['status']}] {chk['title']}" + (f" - {chk.get('detail')}" if chk.get("detail") else ""))
        sev: dict[str, int] = {}
        for f in ev["findings"]:
            sev[f["severity"]] = sev.get(f["severity"], 0) + 1
        if sev:
            out.append("  findings: " + ", ".join(f"{k}={sev[k]}" for k in sorted(sev, key=SEVERITY_ORDER.__getitem__)))
        agent = [c for c in ev["claims"] if c["source"] != "forge"]
        if agent:
            out.append(f"  agent/user statements (unverified): {len(agent)}")
    if verdict:
        out.append(f"RELEASE VERDICT: {verdict['verdict']}")
        out += [f"  blocker: {b}" for b in verdict["blockers"]]
        out += [f"  gap: {g}" for g in verdict["gaps"]]
    return "\n".join(out)
