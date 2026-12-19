"""Heuristic review rules applied to a diff.

These are pattern checks, not semantic review. Each finding states the rule,
file, line and the matched (redacted) text so a human can confirm it.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any

from forge.diffing import FileChange
from forge.redaction import redact_text
from forge.secrets import scan_text

TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs)(/|$)|(^|/)(test_[^/]+|[^/]+_test\.[a-z]+|[^/]+\.(test|spec)\.[a-z]+)$", re.I
)
CODE_SUFFIXES = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".rb",
    ".php",
    ".cs",
    ".swift",
    ".c",
    ".cc",
    ".cpp",
}
DOC_SUFFIXES = {".md", ".rst", ".txt", ".adoc"}

# (rule id, severity, category, title, regex, applicable suffixes or None, remediation, confidence)
LINE_RULES: list[tuple[str, str, str, str, re.Pattern[str], set[str] | None, str, str]] = [
    (
        "merge-conflict-marker",
        "high",
        "correctness",
        "Unresolved merge conflict marker",
        re.compile(r"^(<{7}|>{7}|={7})(\s|$)"),
        None,
        "Resolve the conflict and remove the markers.",
        "high",
    ),
    (
        "tls-verification-disabled",
        "high",
        "security",
        "TLS certificate verification disabled",
        re.compile(
            r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0"
        ),
        None,
        "Keep verification on; trust a specific CA bundle instead.",
        "high",
    ),
    (
        "shell-true",
        "high",
        "security",
        "subprocess with shell=True",
        re.compile(r"shell\s*=\s*True"),
        {".py"},
        "Pass an argument list with shell=False.",
        "medium",
    ),
    (
        "eval-exec",
        "medium",
        "security",
        "Dynamic code execution (eval/exec)",
        re.compile(r"(?<![\w.])(eval|exec)\s*\("),
        {".py", ".js", ".ts", ".jsx", ".tsx", ".php", ".rb"},
        "Avoid evaluating dynamic strings; parse data explicitly.",
        "medium",
    ),
    (
        "unsafe-yaml-load",
        "medium",
        "security",
        "yaml.load without SafeLoader",
        re.compile(r"yaml\.load\((?![^)]*Loader\s*=\s*yaml\.(Safe|CSafe)Loader)"),
        {".py"},
        "Use yaml.safe_load.",
        "medium",
    ),
    (
        "pickle-load",
        "medium",
        "security",
        "Deserialising with pickle",
        re.compile(r"pickle\.loads?\("),
        {".py"},
        "Never unpickle untrusted data; use JSON or a schema'd format.",
        "low",
    ),
    (
        "sql-string-building",
        "medium",
        "security",
        "SQL built from string formatting",
        re.compile(
            r"""(?i)(execute|query|raw)\s*\(\s*(f["']|["'][^"']*\b(select|insert|update|delete)\b[^"']*["']\s*(%|\+|\.format))"""
        ),
        None,
        "Use parameterised queries.",
        "medium",
    ),
    (
        "inner-html",
        "medium",
        "security",
        "Raw HTML injection sink",
        re.compile(r"\.innerHTML\s*=|dangerouslySetInnerHTML|v-html="),
        {".js", ".jsx", ".ts", ".tsx", ".vue", ".html"},
        "Render text safely or sanitise with a vetted library.",
        "medium",
    ),
    (
        "world-writable",
        "medium",
        "security",
        "World-writable permissions",
        re.compile(r"chmod\s+(-R\s+)?777|0o?777\b"),
        None,
        "Grant the minimum permissions required.",
        "medium",
    ),
    (
        "debugger-statement",
        "medium",
        "maintainability",
        "Debugger breakpoint left in code",
        re.compile(r"^\s*(debugger;?|breakpoint\(\)|import pdb|pdb\.set_trace\(\)|binding\.pry)\s*$"),
        None,
        "Remove the breakpoint.",
        "high",
    ),
    (
        "test-skipped",
        "medium",
        "testing",
        "Test disabled or skipped",
        re.compile(
            r"@pytest\.mark\.skip\b|@unittest\.skip|\b(it|describe|test)\.skip\(|\bxit\(|\bxdescribe\(|t\.Skip\(|#\[ignore\]"
        ),
        None,
        "Fix the test or document why it is skipped with a tracking issue.",
        "high",
    ),
    (
        "lint-suppressed",
        "low",
        "maintainability",
        "Lint/type check suppressed",
        re.compile(r"#\s*noqa\b|#\s*type:\s*ignore|eslint-disable|@ts-ignore|@ts-nocheck|//\s*nolint"),
        None,
        "Prefer fixing the underlying issue; justify suppressions inline.",
        "high",
    ),
    (
        "console-log",
        "low",
        "maintainability",
        "console.log added",
        re.compile(r"\bconsole\.log\("),
        {".js", ".jsx", ".ts", ".tsx"},
        "Remove or use the project logger.",
        "medium",
    ),
    (
        "todo-added",
        "info",
        "maintainability",
        "TODO/FIXME added",
        re.compile(r"\b(TODO|FIXME|XXX|HACK)\b"),
        None,
        "Track the follow-up in an issue.",
        "high",
    ),
    (
        "gha-pull-request-target",
        "high",
        "ci",
        "pull_request_target trigger",
        re.compile(r"^\s*pull_request_target\s*:"),
        {".yml", ".yaml"},
        "pull_request_target runs with secrets on untrusted code; use pull_request unless you fully understand the risk.",
        "high",
    ),
    (
        "gha-unpinned-action",
        "low",
        "ci",
        "Third-party action not pinned to a commit SHA",
        re.compile(r"^\s*-?\s*uses:\s*(?!\./)(?!actions/)[\w.\-]+/[\w.\-/]+@(?![0-9a-f]{40}\b)\S+"),
        {".yml", ".yaml"},
        "Pin third-party actions to a full commit SHA.",
        "high",
    ),
    (
        "unsafe-deserialization",
        "medium",
        "security",
        "Deserialization that can execute code or build arbitrary objects",
        re.compile(
            r"\bObjectInputStream\b|\bBinaryFormatter\b|\bunserialize\s*\(|\bMarshal\.load\b|"
            r"\bmarshal\.loads?\s*\(|\bjsonpickle\.decode\s*\(|\bshelve\.open\s*\("
        ),
        None,
        "Only deserialize trusted data; prefer JSON with an explicit schema.",
        "medium",
    ),
    (
        "pipe-to-shell",
        "high",
        "security",
        "Remote script piped straight into a shell",
        re.compile(r"\b(curl|wget)\b[^|\n]*\|\s*(sudo\s+)?(ba|z|da)?sh\b"),
        None,
        "Download to a file, verify a checksum or signature, then run it.",
        "high",
    ),
    (
        "jwt-verification-disabled",
        "high",
        "security",
        "Token signature verification disabled",
        re.compile(
            r"[\"']verify_signature[\"']\s*:\s*False|algorithms\s*=\s*\[\s*[\"']none[\"']|"
            r"jwt\.decode\([^)]*verify\s*=\s*False"
        ),
        None,
        "Always verify token signatures with an explicit algorithm allow-list.",
        "medium",
    ),
    (
        "csrf-disabled",
        "medium",
        "security",
        "CSRF protection disabled",
        re.compile(r"@csrf_exempt\b|csrf\(\)\s*\.\s*disable\(\)|WTF_CSRF_ENABLED\s*=\s*False"),
        None,
        "Keep CSRF protection on for state-changing endpoints that use cookies.",
        "medium",
    ),
    (
        "privileged-container",
        "high",
        "deployment",
        "Container or pod granted host-level privileges",
        re.compile(
            r"\bprivileged:\s*true\b|\ballowPrivilegeEscalation:\s*true\b|\bhost(Network|PID|IPC):\s*true\b|"
            r"--privileged\b"
        ),
        None,
        "Drop the privilege; grant only the specific capabilities the workload needs.",
        "high",
    ),
    (
        "container-runs-as-root",
        "medium",
        "deployment",
        "Container explicitly runs as root",
        re.compile(r"^\s*USER\s+(root|0)(:\S+)?\s*$|\brunAsUser:\s*0\b|\brunAsNonRoot:\s*false\b"),
        None,
        "Run as an unprivileged user.",
        "high",
    ),
    (
        "dependency-from-url",
        "medium",
        "dependencies",
        "Dependency installed from a VCS or direct URL",
        re.compile(r"git\+(https?|ssh)://|\bhttps?://\S+\.(tar\.gz|tgz|zip|whl)\b|[\"']github:[\w.-]+/"),
        {".txt", ".json", ".toml", ".cfg", ".in", ""},
        "Prefer a pinned registry release; if a URL is required, pin a commit or a hash.",
        "medium",
    ),
]

IMPACT = {
    "security": "If the input is attacker-controlled this can lead to code execution, data exposure or a bypassed control.",
    "secrets": "Anyone with read access to the repository or its history can use the credential.",
    "testing": "Regressions could reach users without a failing test.",
    "ci": "A compromised or misconfigured pipeline can leak secrets or ship unverified code.",
    "deployment": "A compromised workload gets more access to the host or cluster than it needs.",
    "dependencies": "Unreviewed code enters the build and every environment that installs it.",
    "correctness": "The code may not build, or may behave differently from what was reviewed.",
    "maintainability": "Harder to review and maintain; debug code may ship.",
}
ASSERTION = re.compile(r"\bassert\w*\b|\bexpect\s*\(|\bshould\b|\bt\.(Error|Fatal)f?\s*\(|\bassert_\w+!")

LOCKFILES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "uv.lock",
    "Cargo.lock",
    "Gemfile.lock",
    "composer.lock",
    "go.sum",
}
MANIFESTS = {
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "Cargo.toml",
    "Gemfile",
    "composer.json",
    "go.mod",
    "setup.py",
}


def is_test_path(path: str) -> bool:
    return bool(TEST_PATH.search(path))


def _finding(
    findings: list[dict[str, Any]],
    rule: str,
    severity: str,
    category: str,
    title: str,
    file: str | None,
    line: int | None,
    evidence: str,
    detail: str,
    remediation: str,
    confidence: str,
) -> None:
    findings.append(
        {
            "id": f"review-{len(findings) + 1}",
            "rule": f"review/{rule}",
            "severity": severity,
            "category": category,
            "title": title,
            "file": file,
            "line": line,
            "evidence": redact_text(evidence)[0][:240],
            "detail": f"{detail} Impact: {IMPACT[category]}" if category in IMPACT else detail,
            "remediation": remediation,
            "confidence": confidence,
        }
    )


def review_changes(files: list[FileChange]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for fc in files:
        suffix = PurePosixPath(fc.path).suffix.lower()
        name = PurePosixPath(fc.path).name
        if fc.status == "deleted":
            if is_test_path(fc.path):
                _finding(
                    findings,
                    "test-deleted",
                    "high",
                    "testing",
                    "Test file deleted",
                    fc.path,
                    None,
                    fc.path,
                    "Deleting tests can hide regressions.",
                    "Confirm the behaviour is covered elsewhere.",
                    "high",
                )
            continue
        if (
            name in {".env", ".env.local", ".env.production"}
            or name.endswith(".pem")
            or name in {"id_rsa", "id_ed25519"}
        ):
            _finding(
                findings,
                "sensitive-file-added",
                "critical",
                "secrets",
                f"Sensitive file in change set: {name}",
                fc.path,
                None,
                fc.path,
                "This file type usually contains credentials.",
                "Remove it from the change, add it to .gitignore and rotate any exposed credential.",
                "high",
            )
        if fc.binary or fc.additions > 5000:
            _finding(
                findings,
                "large-or-binary",
                "low",
                "maintainability",
                "Large or binary file change",
                fc.path,
                None,
                f"{fc.additions} added lines, binary={fc.binary}",
                "Large/binary changes are hard to review.",
                "Confirm the file belongs in version control (consider LFS or a build artefact).",
                "high",
            )
        if fc.added_lines:
            text = "\n".join(t for _, t in fc.added_lines)
            # scan_text redacts each matched value before it is stored, so these hold no secret text.
            leak_hits: list[dict[str, Any]] = []
            scan_text(text, fc.path, leak_hits, rule_prefix="review/secret")
            line_map = [ln for ln, _ in fc.added_lines]
            for sf in leak_hits:
                sf["id"] = f"review-{len(findings) + 1}"
                idx = (sf.get("line") or 1) - 1
                sf["line"] = line_map[idx] if 0 <= idx < len(line_map) else None
                findings.append(sf)
        if suffix in DOC_SUFFIXES and not name.startswith(("requirements", "constraints")):
            continue
        for lineno, content in fc.added_lines:
            for rule, sev, cat, title, rx, suffixes, remediation, conf in LINE_RULES:
                if suffixes is not None and suffix not in suffixes:
                    continue
                if (
                    rule == "test-skipped"
                    and not is_test_path(fc.path)
                    and suffix not in {".py", ".js", ".ts", ".go", ".rs"}
                ):
                    continue
                if rule.startswith("gha-") and ".github/workflows/" not in fc.path:
                    continue
                if rx.search(content):
                    _finding(
                        findings,
                        rule,
                        sev,
                        cat,
                        title,
                        fc.path,
                        lineno,
                        content.strip(),
                        f"Matched rule {rule} on an added line.",
                        remediation,
                        conf,
                    )
    for fc in files:
        if fc.status == "deleted" or not is_test_path(fc.path):
            continue
        removed = sum(1 for line in fc.removed_lines if ASSERTION.search(line))
        added = sum(1 for _, line in fc.added_lines if ASSERTION.search(line))
        if removed > added:
            _finding(
                findings,
                "assertions-removed",
                "medium",
                "testing",
                "Test assertions removed",
                fc.path,
                None,
                f"{removed} assertion line(s) removed, {added} added",
                "The change removes more assertions than it adds, which can weaken the test.",
                "Confirm each removed assertion is obsolete or covered elsewhere.",
                "medium",
            )
    changed = [f for f in files if f.status != "deleted"]
    code_changed = [
        f for f in changed if PurePosixPath(f.path).suffix.lower() in CODE_SUFFIXES and not is_test_path(f.path)
    ]
    tests_changed = [f for f in files if is_test_path(f.path)]
    if code_changed and not tests_changed:
        sample = ", ".join(f.path for f in code_changed[:5])
        _finding(
            findings,
            "no-test-changes",
            "medium",
            "testing",
            "Code changed without test changes",
            None,
            None,
            sample,
            f"{len(code_changed)} source file(s) changed and no test files changed.",
            "Add or update tests covering the change, or state why existing tests cover it.",
            "medium",
        )
    names = {PurePosixPath(f.path).name for f in files}
    if names & LOCKFILES and not names & MANIFESTS:
        _finding(
            findings,
            "lockfile-only",
            "low",
            "dependencies",
            "Lockfile changed without manifest change",
            None,
            None,
            ", ".join(sorted(names & LOCKFILES)),
            "Dependency resolution changed without a declared dependency change.",
            "Confirm the lockfile update is intended (e.g. not an accidental upgrade).",
            "medium",
        )
    if names & MANIFESTS:
        _finding(
            findings,
            "dependency-manifest-changed",
            "info",
            "dependencies",
            "Dependency manifest changed",
            None,
            None,
            ", ".join(sorted(names & MANIFESTS)),
            "New or changed dependencies need licence and security review.",
            "Review added packages (maintainer, licence, advisories).",
            "high",
        )
    return findings
