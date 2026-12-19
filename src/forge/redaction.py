"""Secret detection patterns and redaction.

Redaction is applied when evidence is written, so secret values never reach
disk or terminal output produced by Forge. Detection is regex-based and has
known false negatives (see docs/SECURITY-MODEL.md).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

REDACTED = "[REDACTED]"


@dataclass(frozen=True)
class SecretPattern:
    id: str
    description: str
    regex: re.Pattern[str]
    # Index of the capture group holding the secret value (0 = whole match).
    group: int = 0


def _p(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(pattern, flags)


_SECRET_WORDS = (
    r"(?:password|passwd|pwd|secret|client[_-]?secret|api[_-]?key|apikey|access[_-]?key|"
    r"secret[_-]?key|auth[_-]?token|access[_-]?token|refresh[_-]?token|token|private[_-]?key|"
    r"db[_-]?pass(?:word)?|credentials?)"
)

PATTERNS: tuple[SecretPattern, ...] = (
    SecretPattern(
        "private-key-block",
        "PEM private key block",
        _p(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----[\s\S]*?(?:-----END (?:[A-Z0-9]+ )*PRIVATE KEY-----|\Z)"),
    ),
    SecretPattern("aws-access-key-id", "AWS access key id", _p(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    SecretPattern(
        "aws-secret-access-key",
        "AWS secret access key assignment",
        _p(r"(?i)aws_?secret_?access_?key[\"'\s:=]+([A-Za-z0-9/+=]{40})"),
        1,
    ),
    SecretPattern(
        "github-token", "GitHub token", _p(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{22,255})\b")
    ),
    SecretPattern("gitlab-token", "GitLab personal access token", _p(r"\bglpat-[A-Za-z0-9_\-]{20,}\b")),
    SecretPattern("slack-token", "Slack token", _p(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    SecretPattern("slack-webhook", "Slack webhook URL", _p(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+")),
    SecretPattern("stripe-key", "Stripe secret/restricted key", _p(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    SecretPattern("google-api-key", "Google API key", _p(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    SecretPattern("anthropic-key", "Anthropic API key", _p(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    SecretPattern("openai-key", "OpenAI-style API key", _p(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{20,}\b")),
    SecretPattern("npm-token", "npm access token", _p(r"\bnpm_[A-Za-z0-9]{36}\b")),
    SecretPattern("pypi-token", "PyPI upload token", _p(r"\bpypi-[A-Za-z0-9_\-]{50,}\b")),
    SecretPattern("sendgrid-key", "SendGrid API key", _p(r"\bSG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}\b")),
    SecretPattern("twilio-key", "Twilio API key", _p(r"\bSK[0-9a-fA-F]{32}\b")),
    SecretPattern(
        "jwt",
        "JSON Web Token",
        _p(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b"),
    ),
    SecretPattern(
        "bearer-token",
        "Authorization bearer/basic credential",
        _p(r"(?i)\b(?:authorization\s*[:=]\s*)?(?:bearer|basic)\s+([A-Za-z0-9._~+/\-]{16,}=*)"),
        1,
    ),
    SecretPattern(
        "url-credentials",
        "Credentials embedded in URL",
        _p(r"(?i)\b[a-z][a-z0-9+.\-]*://[^\s:/@]+:([^\s@/]{3,})@"),
        1,
    ),
    SecretPattern(
        "assignment",
        "Secret-looking key/value assignment",
        _p(
            r"(?i)(?<![A-Za-z0-9])[A-Za-z0-9_.\-]*" + _SECRET_WORDS + r"[A-Za-z0-9_.\-]*"
            r"[\"']?[ \t]*(?::|=|=>)[ \t]*(?!\s)[\"']?([^\s\"',;}{]{6,})"
        ),
        1,
    ),
)

# Values that look like assignments but are clearly not secrets.
_PLACEHOLDER = re.compile(
    r"(?i)^(?:\$\{?[A-Z_][A-Z0-9_]*\}?|<[^>]+>|\*+|x{4,}|changeme|example|placeholder|redacted|"
    r"\[redacted\]|none|null|true|false|undefined|your[_-].*|dummy|test|os\.environ.*|process\.env.*|"
    r"getenv.*|env\(.*|secrets\..*|\{\{.*\}\}|settings\..*|config\..*|self\..*|required|optional|str|string|"
    r"input|password|secret|token)$"
)


@dataclass(frozen=True)
class SecretMatch:
    pattern_id: str
    description: str
    start: int
    end: int


def _is_placeholder(value: str) -> bool:
    if value.strip()[:1] in "([`":
        return True  # inline code, tuples and lists are code, not literal secrets
    value = value.strip().strip("\"'`")
    if _PLACEHOLDER.match(value):
        return True
    # Function calls, type subscripts, tuples/lists and inline code are code, not literal secrets.
    if re.match(r"^[A-Za-z_][A-Za-z0-9_.]*[(\[]", value) or value[:1] in "([`":
        return True
    # A single plain lowercase word ("critical", "signature") has far too little entropy to be a
    # credential worth reporting; real secrets almost always mix case, digits or symbols.
    if re.fullmatch(r"[a-z]+(?:[-_][a-z]+)*", value) and len(value) < 20:
        return True
    # Regular-expression source (alternations of escaped tokens) is code.
    return "|" in value and "\\" in value


_SENTENCE = re.compile(r"""(?P<q>["'])(?P<body>[^"'\n]*)(?P=q)""")


def _is_quoted_sentence(text: str, start: int) -> bool:
    """True when the value opens a quoted English sentence ("Anyone with access can ... .").

    Five or more words ending in sentence punctuation is prose, not a passphrase. Shorter quoted
    phrases, including multi-word passphrases, are still reported.
    """
    if start == 0 or text[start - 1] not in "\"'":
        return False
    m = _SENTENCE.match(text, start - 1)
    if not m:
        return False
    body = m.group("body").strip()
    return len(body.split()) >= 5 and body[-1:] in ".!?"


def find_secrets(text: str) -> Iterator[SecretMatch]:
    """Yield non-overlapping secret spans (value only, where a group is defined)."""
    spans: list[SecretMatch] = []
    for pat in PATTERNS:
        for m in pat.regex.finditer(text):
            start, end = m.span(pat.group)
            if start < 0:
                continue
            value = text[start:end]
            if pat.id == "assignment" and (_is_placeholder(value) or _is_quoted_sentence(text, start)):
                continue
            if pat.id in {"bearer-token", "url-credentials"} and _is_placeholder(value):
                continue
            spans.append(SecretMatch(pat.id, pat.description, start, end))
    spans.sort(key=lambda s: (s.start, -(s.end - s.start)))
    last_end = -1
    for span in spans:
        if span.start >= last_end:
            yield span
            last_end = span.end


def redact_text(text: str) -> tuple[str, int]:
    """Return (redacted_text, number_of_redactions)."""
    matches = list(find_secrets(text))
    if not matches:
        return text, 0
    out: list[str] = []
    pos = 0
    for m in matches:
        out.append(text[pos : m.start])
        out.append(REDACTED)
        pos = m.end
    out.append(text[pos:])
    return "".join(out), len(matches)


_SENSITIVE_KEY = re.compile(r"(?i)" + _SECRET_WORDS)


def redact_obj(obj: Any) -> tuple[Any, int]:
    """Recursively redact strings inside JSON-like data.

    Values stored under secret-looking keys are redacted entirely.
    """
    count = 0

    def walk(value: Any, key: str | None = None) -> Any:
        nonlocal count
        if isinstance(value, str):
            if key is not None and _SENSITIVE_KEY.search(key) and value and not _is_placeholder(value):
                count += 1
                return REDACTED
            red, n = redact_text(value)
            count += n
            return red
        if isinstance(value, dict):
            return {k: walk(v, str(k)) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [walk(v) for v in value]
        return value

    return walk(obj), count


def redact_env(env: dict[str, str]) -> dict[str, str]:
    """Return environment variable names with values hidden (names only are safe to record)."""
    return dict.fromkeys(sorted(env), "<set>")
