"""Evidence record construction, persistence and loading."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge import EVIDENCE_SCHEMA_VERSION, __version__
from forge.evidence.schema import validate_named
from forge.redaction import redact_obj
from forge.states import Status, aggregate_status

SCHEMA_FILE = f"evidence-{EVIDENCE_SCHEMA_VERSION}.json"
CLAIM_BASES = (
    "observed",
    "user-provided",
    "assumption",
    "hypothesis",
    "action",
    "test-result",
    "verified",
    "uncertainty",
)
SEVERITIES = ("critical", "high", "medium", "low", "info")

BASE_LIMITATIONS = ("Forge records what its own commands observed; it does not verify statements made by an agent.",)


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def environment_info() -> dict[str, Any]:
    """Coarse, non-identifying environment facts (no hostname, user name or paths)."""
    return {
        "os": platform.system() or sys.platform,
        "os_release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "ci": bool(os.environ.get("CI")),
    }


def project_identity(root: Path, root_commit: str | None) -> dict[str, Any]:
    name = root.resolve().name
    if root_commit:
        return {
            "name": name,
            "id": hashlib.sha256(root_commit.encode()).hexdigest()[:16],
            "id_source": "git-root-commit",
        }
    return {"name": name, "id": hashlib.sha256(name.encode()).hexdigest()[:16], "id_source": "path-name"}


@dataclass
class Evidence:
    operation: str
    project: dict[str, Any] = field(default_factory=lambda: {"name": "", "id": "", "id_source": "none"})
    command_line: list[str] = field(default_factory=list)
    inspected_files: list[str] = field(default_factory=list)
    actions: list[dict[str, str]] = field(default_factory=list)
    commands: list[dict[str, Any]] = field(default_factory=list)
    checks: list[dict[str, Any]] = field(default_factory=list)
    tests: dict[str, Any] | None = None
    findings: list[dict[str, Any]] = field(default_factory=list)
    claims: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=lambda: list(BASE_LIMITATIONS))
    data: dict[str, Any] = field(default_factory=dict)
    status_override: Status | None = None
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: str = field(default_factory=utc_now)

    def action(self, kind: str, description: str) -> None:
        self.actions.append({"kind": kind, "description": description})

    def check(
        self,
        id: str,
        title: str,
        status: Status,
        detail: str = "",
        kind: str = "",
        evidence: list[str] | None = None,
        tests: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry: dict[str, Any] = {"id": id, "title": title, "status": Status(status).value}
        if kind:
            entry["kind"] = kind
        if detail:
            entry["detail"] = detail
        if evidence:
            entry["evidence"] = evidence
        if tests is not None:
            entry["tests"] = tests
        self.checks.append(entry)
        return entry

    def claim(self, basis: str, text: str, source: str = "forge", refs: list[str] | None = None) -> None:
        if basis not in CLAIM_BASES:
            raise ValueError(f"unknown claim basis {basis!r}; expected one of {', '.join(CLAIM_BASES)}")
        entry: dict[str, Any] = {"basis": basis, "text": text, "source": source, "timestamp": utc_now()}
        if refs:
            entry["refs"] = refs
        self.claims.append(entry)

    @property
    def status(self) -> Status:
        if self.status_override is not None:
            return self.status_override
        states = [c["status"] for c in self.checks]
        if self.errors and not states:
            return Status.ERROR
        agg = aggregate_status(states)
        if self.errors and agg == Status.PASS:
            return Status.ERROR
        return agg

    def to_dict(self) -> dict[str, Any]:
        raw: dict[str, Any] = {
            "schema": "forge.evidence",
            "schema_version": EVIDENCE_SCHEMA_VERSION,
            "run_id": self.run_id,
            "timestamp": self.timestamp,
            "project": self.project,
            "operation": self.operation,
            "tool": {"name": "forge", "version": __version__, "command": self.command_line},
            "environment": environment_info(),
            "inspected_files": sorted(set(self.inspected_files)),
            "actions": self.actions,
            "commands": self.commands,
            "checks": self.checks,
            "tests": self.tests,
            "findings": self.findings,
            "claims": self.claims,
            "warnings": self.warnings,
            "errors": self.errors,
            "status": self.status.value,
            "limitations": self.limitations,
            "data": self.data,
            "redaction": {"applied": True, "count": 0},
        }
        redacted, count = redact_obj(_strip_home(raw))
        redacted["redaction"] = {"applied": True, "count": count}
        # The schema/run metadata must never be altered by redaction.
        for key in ("schema", "schema_version", "run_id", "timestamp", "status"):
            redacted[key] = raw[key]
        return dict(redacted)


def _strip_home(obj: Any) -> Any:
    """Replace the user's home directory prefix with '~' so evidence does not leak account names."""
    home = str(Path.home())
    if len(home) < 4:
        return obj
    variants = {home, home.replace("\\", "/")}

    def walk(v: Any) -> Any:
        if isinstance(v, str):
            for h in variants:
                v = v.replace(h, "~")
            return v
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        return v

    return walk(obj)


def write_evidence(record: dict[str, Any], path: Path) -> None:
    problems = validate_named(record, SCHEMA_FILE)
    if problems:
        raise ValueError("refusing to write invalid evidence: " + "; ".join(problems[:5]))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(record, indent=2, sort_keys=False, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


class EvidenceLoadError(Exception):
    pass


def load_evidence(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise EvidenceLoadError(f"{path}: cannot read ({exc.strerror or exc})") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise EvidenceLoadError(f"{path}: corrupt JSON at line {exc.lineno} column {exc.colno}: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise EvidenceLoadError(f"{path}: evidence must be a JSON object")
    if data.get("schema") != "forge.evidence":
        raise EvidenceLoadError(f"{path}: not a forge evidence record (schema={data.get('schema')!r})")
    if data.get("schema_version") != EVIDENCE_SCHEMA_VERSION:
        raise EvidenceLoadError(
            f"{path}: unsupported evidence schema_version {data.get('schema_version')!r} "
            f"(this forge supports {EVIDENCE_SCHEMA_VERSION})"
        )
    problems = validate_named(data, SCHEMA_FILE)
    if problems:
        raise EvidenceLoadError(f"{path}: schema violations: " + "; ".join(problems[:8]))
    contradictions = consistency_problems(data)
    if contradictions:
        raise EvidenceLoadError(
            f"{path}: evidence contradicts itself (edited by hand or by an agent?): " + "; ".join(contradictions[:8])
        )
    return data


def consistency_problems(data: dict[str, Any]) -> list[str]:
    """Contradictions inside one record that Forge itself never writes.

    These catch the simplest tampering, such as flipping a failed check to PASS, without
    signatures. They do not prove a record is genuine: someone who edits every field
    consistently is not detected (evidence files are not signed).
    """
    problems: list[str] = []
    commands = {c.get("id"): c for c in data.get("commands", []) if isinstance(c, dict)}
    passing_checks = 0
    for check in data.get("checks", []):
        cid, status = check.get("id"), check.get("status")
        tests = check.get("tests")
        if status == "PASS":
            passing_checks += 1
            if isinstance(tests, dict):
                bad = int(tests.get("failed", 0) or 0) + int(tests.get("errors", 0) or 0)
                if bad:
                    problems.append(f"check {cid!r} is PASS but records {bad} failed or errored test(s)")
                ran = int(tests.get("passed", 0) or 0) + bad
                if check.get("kind") == "test" and ran == 0:
                    problems.append(f"check {cid!r} is PASS but no test ran")
            cmd = commands.get(cid)
            if cmd is not None and cmd.get("exit_code") not in (0, None):
                problems.append(f"check {cid!r} is PASS but its command exited {cmd.get('exit_code')}")
            if cmd is not None and cmd.get("exit_code") is None and cmd.get("status") not in (None, "PASS"):
                problems.append(f"check {cid!r} is PASS but its command is {cmd.get('status')}")
    worst = {c.get("status") for c in data.get("checks", [])}
    if data.get("status") == "PASS" and worst & {"FAIL", "ERROR"}:
        problems.append("record status is PASS although a check is FAIL or ERROR")
    return problems
