"""Secret scanning. Findings record location and type, never the secret value."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from forge.paths import read_text_capped, relpath, walk_files
from forge.redaction import REDACTED, find_secrets, redact_text

SKIP_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".whl",
    ".lock",
    ".svg",
    ".woff",
    ".woff2",
}
SENSITIVE_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.prod",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    ".npmrc",
    ".pypirc",
    "credentials",
    ".netrc",
    "secrets.json",
    "service-account.json",
}
SEVERITY = {
    "private-key-block": "critical",
    "aws-access-key-id": "critical",
    "aws-secret-access-key": "critical",
    "github-token": "critical",
    "gitlab-token": "critical",
    "stripe-key": "critical",
    "anthropic-key": "critical",
    "openai-key": "critical",
    "npm-token": "critical",
    "pypi-token": "critical",
    "slack-token": "high",
    "slack-webhook": "high",
    "google-api-key": "high",
    "sendgrid-key": "high",
    "twilio-key": "high",
    "jwt": "medium",
    "bearer-token": "high",
    "url-credentials": "high",
    "assignment": "medium",
}


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_text(text: str, rel: str, findings: list[dict[str, Any]], *, rule_prefix: str = "secret") -> None:
    lines = text.splitlines()
    for m in find_secrets(text):
        line = line_of(text, m.start)
        preview = redact_text(lines[line - 1] if line - 1 < len(lines) else "")[0].strip()
        if REDACTED not in preview:
            preview = REDACTED
        findings.append(
            {
                "id": f"{rule_prefix}-{len(findings) + 1}",
                "rule": f"{rule_prefix}/{m.pattern_id}",
                "severity": SEVERITY.get(m.pattern_id, "medium"),
                "category": "secrets",
                "title": f"Possible {m.description}",
                "file": rel,
                "line": line,
                "evidence": preview[:240],
                "detail": "Value withheld. Pattern-based detection; confirm manually.",
                "remediation": "Remove the value from the file and from git history if committed; rotate the credential; "
                "load it from the environment or a secret manager.",
                "confidence": "medium" if m.pattern_id in {"assignment", "jwt", "bearer-token"} else "high",
            }
        )


def scan_path(root: Path, max_files: int = 20000) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    skipped: list[str] = []
    scanned = 0
    targets: list[Path]
    truncated = False
    if root.is_file():
        targets, base = [root], root.parent
    else:
        targets, truncated = walk_files(root, max_files=max_files)
        base = root
    for f in targets:
        rel = relpath(f, base)
        if f.name in SENSITIVE_FILENAMES:
            findings.append(
                {
                    "id": f"secret-file-{len(findings) + 1}",
                    "rule": "secret/sensitive-file",
                    "severity": "high",
                    "category": "secrets",
                    "title": f"Sensitive file present: {f.name}",
                    "file": rel,
                    "line": None,
                    "detail": "Files of this name commonly hold credentials. Confirm it is git-ignored and not committed.",
                    "remediation": "Add to .gitignore; commit a template (e.g. .env.example) with names only.",
                    "confidence": "medium",
                }
            )
        if f.suffix.lower() in SKIP_SUFFIXES:
            continue
        text, problem = read_text_capped(f)
        if text is None:
            if problem not in ("binary",):
                skipped.append(f"{rel}: {problem}")
            continue
        if problem == "truncated":
            skipped.append(f"{rel}: only the first 2 MiB were scanned")
        scanned += 1
        scan_text(text, rel, findings)
    return {"files_scanned": scanned, "findings": findings, "skipped": skipped, "inventory_truncated": truncated}
