import itertools

import pytest

from forge.redaction import REDACTED, find_secrets, redact_obj, redact_text

# Built at runtime so that no realistic token literal is committed to the repository.
GH = "ghp_" + "A1b2C3d4E5" * 4
ANTHROPIC = "sk-ant-api03-" + "x7Y8z9" * 6
STRIPE = "sk_" + "live_" + "Q" * 24
SLACK = "xoxb-" + "1234567890-abcdefghij"


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        (f"token={GH}", GH),
        (f"ANTHROPIC_API_KEY={ANTHROPIC}", ANTHROPIC),
        (f"stripe: {STRIPE}", STRIPE),
        (f"slack {SLACK}", SLACK),
        ("aws_access_key_id = AKIAIOSFODNN7EXAMPLE", "AKIAIOSFODNN7EXAMPLE"),
        ("password=hunter2hunter2", "hunter2hunter2"),
        ('"db_password": "s3cr3t-value"', "s3cr3t-value"),
        ("Authorization: Bearer abcdefghijklmnopqrstuvwx0123", "abcdefghijklmnopqrstuvwx0123"),
        ("postgres://admin:pa55word!@db.internal:5432/app", "pa55word!"),
        ("client_secret: Zm9vYmFyYmF6cXV4", "Zm9vYmFyYmF6cXV4"),
    ],
)
def test_detects_and_redacts(text, secret):
    red, n = redact_text(text)
    assert n >= 1
    assert secret not in red
    assert REDACTED in red


def test_private_key_block_fully_removed():
    key = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA" + "q" * 64 + "\n-----END RSA PRIVATE KEY-----"
    red, n = redact_text(f"before\n{key}\nafter")
    assert "MIIEow" not in red and "before" in red and "after" in red and n == 1


def test_truncated_private_key_still_removed():
    red, _ = redact_text("-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjEAAAAA")
    assert "b3BlbnNz" not in red


@pytest.mark.parametrize(
    "text",
    [
        "api_key = os.environ['API_KEY']",
        "token: ${{ secrets.DEPLOY_TOKEN }}",
        "PASSWORD=${DB_PASSWORD}",
        "password: <your-password>",
        "password = getenv('X')",
        "request completed status=200 duration_ms=31",
        "secret_key = settings.SECRET_KEY",
    ],
)
def test_placeholders_not_redacted(text):
    assert redact_text(text) == (text, 0)


def test_redact_obj_sensitive_keys_and_nested():
    data = {"env": {"API_TOKEN": "abcdef123456"}, "list": [f"use {GH}"], "count": 3, "password": "${PW}"}
    red, n = redact_obj(data)
    assert red["env"]["API_TOKEN"] == REDACTED
    assert GH not in red["list"][0]
    assert red["count"] == 3
    assert red["password"] == "${PW}"
    assert n == 2


def test_spans_do_not_overlap():
    text = f"Authorization: Bearer {GH}"
    spans = list(find_secrets(text))
    for a, b in itertools.pairwise(spans):
        assert a.end <= b.start


@pytest.mark.parametrize(
    "line",
    [
        'SEVERITY = {"private-key-block": "critical", "github-token": "critical"}',
        "secret_findings: list[dict[str, Any]] = []",
        "class SecretMatch:\n    pattern_id: str\n",
        '"aws-access-key-id": (re.compile(r"\\b(?:AKIA|ASIA)[0-9A-Z]{16}\\b"), "high"),',
        "- Tokens: signature verified, `alg` pinned.",
        "detects `password=`-style assignments",
        "check out with `persist-credentials: false`, and never",
    ],
)
def test_code_and_prose_are_not_secrets(line):
    assert list(find_secrets(line)) == []


@pytest.mark.parametrize(
    "line",
    [
        "password=Winter2026fixture",
        'API_KEY = "a8F3kLm29QpZx7Rt"',
        "db_password: hunter2hunter2",
        "token=correct-horse-battery-staple-long",
    ],
)
def test_real_looking_assignments_still_found(line):
    assert [m.pattern_id for m in find_secrets(line)] == ["assignment"]


def test_quoted_sentences_are_not_secrets_but_short_values_are():
    from forge.redaction import find_secrets

    prose = '"secrets": "Anyone with read access to the repository can use the credential.",'
    assert not list(find_secrets(prose))
    for line in (
        'password: "Tr0ub4dor&3"',
        "api_secret = 'h7Kq2mZp9vXw'",
        'token = "aB3dE6gH9jK2 is the value."',
    ):
        assert list(find_secrets(line)), line


@pytest.mark.parametrize(
    "text",
    [
        "API_TOKEN=abcdEFGH1234wxyz",
        "PASSWORD=SuperSecret",
        "password: SuperSecret99",
        'password = "hunter2xyz"',
        "db_password: 'Tr0ub4dor&3'",
        '{"client_secret": "9f8e7d6c5b4a3f2e1d0c"}',
    ],
)
def test_real_secret_assignments_are_still_found(text):
    assert list(find_secrets(text)), text


@pytest.mark.parametrize(
    "text",
    [
        "def login(username: bytes, password: bytes) -> None: ...",
        "def create(cls, markdown: Markdown, token: Token) -> Paragraph:",
        "private_key: PrivateKeyTypes | None,",
        "def get_password(self, service, username, password=None):",
        "load_pem_private_key = rust_openssl.keys.load_pem_private_key",
        "DHPrivateKeyWithSerialization = DHPrivateKey",
        "            token = Punctuation",
        "            tokentype = tokentype.parent",
        "    Token.Number: '#a61717',",
        "spwd: 3.0-3.12",
        '_SK_START = b"-----BEGIN OPENSSH PRIVATE KEY-----"\n_SK_END = b"-----END OPENSSH PRIVATE KEY-----"',
    ],
)
def test_code_that_only_names_secrets_is_not_reported(text):
    assert not list(find_secrets(text)), [m.pattern_id for m in find_secrets(text)]
