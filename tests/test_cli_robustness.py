"""Edge cases a first-time user hits: missing files, bad numbers, bad config, odd paths, JSON output.

Every case checks the exit code contract: 2 for a usage problem the user can fix, never a traceback.
"""

from __future__ import annotations

import json

import pytest

from conftest import copy_fixture, needs_git

MISSING = "definitely-missing-file.json"


@pytest.mark.parametrize(
    "args",
    [
        ("inspect", MISSING),
        ("verify", MISSING),
        ("review", MISSING),
        ("diff", MISSING),
        ("scan", "secrets", MISSING),
        ("validate", MISSING),
        ("report", MISSING),
        ("compare", MISSING, MISSING),
        ("tests", "collect", MISSING),
        ("note", MISSING, "--basis", "observed", "--text", "x"),
        ("redact", MISSING),
        ("skills", "validate", "--dir", MISSING),
    ],
)
def test_missing_paths_are_usage_errors(cli, tmp_path, args):
    r = cli(*args, cwd=tmp_path)
    assert r.code in (2, 3), r.err  # 2 usage; redact reports an unreadable input as ERROR
    assert "Traceback" not in r.err
    assert r.err.strip(), "a failure must say why"
    if args[0] != "redact":
        assert r.code == 2


@pytest.mark.parametrize(
    "args",
    [
        ("inspect", ".", "--max-files", "0"),
        ("inspect", ".", "--max-files", "-1"),
        ("verify", ".", "--timeout", "-5"),
        ("verify", ".", "--timeout", "0"),
        ("verify", ".", "--timeout", "nan"),
        ("verify", ".", "--timeout", "inf"),
        ("probe", "tls", "example.invalid", "--warn-days", "-1"),
        ("probe", "http", "https://example.invalid", "--timeout", "-1"),
    ],
)
def test_out_of_range_numbers_are_rejected(cli, tmp_path, args):
    r = cli(*args, cwd=tmp_path)
    assert r.code == 2 and "must be" in r.err, r.err


def test_invalid_config_is_a_usage_error(cli, tmp_path):
    (tmp_path / "forge.toml").write_text("not toml [[[", encoding="utf-8")
    (tmp_path / "ev").mkdir()
    cli("doctor", "--evidence-out", tmp_path / "ev" / "d.json")
    r = cli("report", tmp_path / "ev", "--release", "--project", tmp_path)
    assert r.code == 2 and "invalid configuration" in r.err


def test_wrong_config_type_is_a_usage_error(cli, tmp_path):
    (tmp_path / "forge.toml").write_text("[release]\nrequire = 5\n", encoding="utf-8")
    (tmp_path / "ev").mkdir()
    cli("doctor", "--evidence-out", tmp_path / "ev" / "d.json")
    r = cli("report", tmp_path / "ev", "--release", "--project", tmp_path)
    assert r.code == 2 and "release.require" in r.err


def test_corrupt_evidence_is_reported_not_crashed(cli, tmp_path):
    (tmp_path / "bad.json").write_text('{"broken":', encoding="utf-8")
    r = cli("report", tmp_path / "bad.json")
    assert r.code == 3 and "corrupt JSON" in r.err and "Traceback" not in r.err


@needs_git
def test_paths_with_spaces_and_unicode(cli, tmp_path):
    base = tmp_path / "my projects" / "café ü"
    base.mkdir(parents=True)
    root = copy_fixture("api-regression", base)
    out = base / "evidence dir" / "verify run.json"
    r = cli("verify", root, "--check", "build", "--execute", "--evidence-out", out, "--json")
    assert r.code == 0, r.err
    assert out.is_file()
    r = cli("report", out.parent, "--release", "--require", "build", "--json")
    assert r.code == 0 and r.json()["verdict"]["verdict"] == "READY"


@pytest.mark.parametrize(
    "args",
    [
        ("inspect", "{root}", "--json"),
        ("verify", "{root}", "--json"),
        ("scan", "secrets", "{root}", "--json"),
        ("skills", "list", "--json"),
        ("doctor", "--json"),
        ("version", "--json"),
        ("demo", "list", "--json"),
        ("eval", "list", "--json"),
        ("bench", "list", "--json"),
    ],
)
def test_json_output_is_one_valid_document(cli, tmp_path, args):
    root = copy_fixture("api-regression", tmp_path)
    r = cli(*(a.format(root=root) for a in args))
    assert r.code in (0, 1, 4), r.err
    json.loads(r.out)


def test_large_tree_is_capped_not_slow(cli, tmp_path):
    for d in range(30):
        sub = tmp_path / f"pkg{d}"
        sub.mkdir()
        for f in range(100):
            (sub / f"m{f}.py").write_text("x = 1\n", encoding="utf-8")
    r = cli("inspect", tmp_path, "--max-files", "500", "--json")
    assert r.code == 0
    data = r.json()
    assert data["inventory_truncated"] is True and data["file_count"] <= 500
    assert any("truncated at 500 files" in w for w in data["warnings"])
