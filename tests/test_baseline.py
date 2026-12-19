"""Baseline comparison: separate new failures from pre-existing ones."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from conftest import ROOT, git, needs_git
from forge.baseline import BaselineError, compare, failure_ids, snapshot
from forge.evals.engine import materialise
from forge.testresults import parse_summary_text

UNITTEST_FAIL = """\
F.
======================================================================
FAIL: test_subject (test_mailer.MailerTest.test_subject)
----------------------------------------------------------------------
Traceback (most recent call last):
AssertionError: '#42' not found

----------------------------------------------------------------------
Ran 2 tests in 0.001s

FAILED (failures=1)
"""


def test_unittest_failure_names_parsed():
    r = parse_summary_text(UNITTEST_FAIL)
    assert r["failures"] == ["test_mailer.MailerTest.test_subject"]


def test_old_style_unittest_names():
    text = UNITTEST_FAIL.replace("(test_mailer.MailerTest.test_subject)", "(test_mailer.MailerTest)")
    assert parse_summary_text(text)["failures"] == ["test_mailer.MailerTest.test_subject"]


def test_go_and_cargo_failure_names():
    go = "=== RUN   TestA\n--- FAIL: TestA (0.00s)\n--- PASS: TestB (0.00s)\nFAIL\n"
    assert parse_summary_text(go)["failures"] == ["TestA"]
    cargo = "test a::b ... FAILED\ntest c ... ok\n\ntest result: FAILED. 1 passed; 1 failed; 0 ignored"
    assert parse_summary_text(cargo)["failures"] == ["a::b"]


def _t(failed, names):
    return {"total": 5, "passed": 5 - failed, "failed": failed, "errors": 0, "skipped": 0, "failures": names}


def test_compare_classifies():
    cmp = compare(_t(2, ["a", "b"]), _t(2, ["b", "c"]))
    assert cmp["status"] == "FAIL"
    assert cmp["new_failures"] == ["c"]
    assert cmp["pre_existing"] == ["b"]
    assert cmp["fixed"] == ["a"]


def test_compare_only_pre_existing_is_pass():
    assert compare(_t(1, ["a"]), _t(1, ["a"]))["status"] == "PASS"


def test_compare_unknown_names_inconclusive():
    # Counts without names can never prove "no new failures".
    assert failure_ids(_t(2, ["a"])) is None
    assert compare(_t(1, ["a"]), _t(2, ["a"]))["status"] == "INCONCLUSIVE"
    assert compare(None, _t(0, []))["status"] == "INCONCLUSIVE"
    assert compare(_t(0, []), None)["status"] == "INCONCLUSIVE"


def test_compare_skipped_failure_is_not_called_fixed():
    # An agent "fixes" a failing test by skipping it: same total, one more skip, one fewer run.
    base = {"total": 3, "passed": 2, "failed": 1, "errors": 0, "skipped": 0, "failures": ["t404"]}
    cur = {"total": 3, "passed": 2, "failed": 0, "errors": 0, "skipped": 1, "failures": []}
    cmp = compare(base, cur)
    assert cmp["status"] == "INCONCLUSIVE"
    assert cmp["fixed"] == [] and cmp["unconfirmed"] == ["t404"]
    assert "skipped or removed" in cmp["detail"]


def test_compare_deleted_failure_is_not_called_fixed():
    base = {"total": 3, "passed": 2, "failed": 1, "errors": 0, "skipped": 0, "failures": ["t404"]}
    cur = {"total": 2, "passed": 2, "failed": 0, "errors": 0, "skipped": 0, "failures": []}
    cmp = compare(base, cur)
    assert cmp["status"] == "INCONCLUSIVE" and cmp["unconfirmed"] == ["t404"]


def test_compare_real_fix_is_pass():
    base = {"total": 3, "passed": 2, "failed": 1, "errors": 0, "skipped": 0, "failures": ["t404"]}
    cur = {"total": 3, "passed": 3, "failed": 0, "errors": 0, "skipped": 0, "failures": []}
    cmp = compare(base, cur)
    assert cmp["status"] == "PASS" and cmp["fixed"] == ["t404"] and cmp["unconfirmed"] == []


def test_snapshot_rejects_bad_refs(tmp_path):
    for ref in ("--output=/tmp/x", "a..b", "-x", ""):
        with pytest.raises(BaselineError):
            with snapshot(tmp_path, ref):
                pass


@needs_git
def test_snapshot_does_not_touch_working_tree(tmp_path):
    scenario = json.loads((ROOT / "evals" / "scenarios" / "C-unrelated-failure.json").read_text(encoding="utf-8"))
    repo, _ = materialise(scenario, ROOT / "evals", tmp_path)
    before = git(repo, "status", "--porcelain")
    with snapshot(repo, "HEAD") as snap:
        assert (snap / "shop" / "pricing.py").read_text(encoding="utf-8") != (repo / "shop" / "pricing.py").read_text(
            encoding="utf-8"
        )
        snap_dir = snap
    assert not Path(snap_dir).exists()
    assert git(repo, "status", "--porcelain") == before


@needs_git
def test_verify_baseline_and_compare_cli(cli, tmp_path):
    scenario = json.loads((ROOT / "evals" / "scenarios" / "C-unrelated-failure.json").read_text(encoding="utf-8"))
    repo, _ = materialise(scenario, ROOT / "evals", tmp_path)
    # Break a previously passing test so there is one new and one pre-existing failure.
    (repo / "shop" / "pricing.py").write_text("def order_total(amounts):\n    return 0\n", encoding="utf-8")
    cur = tmp_path / "cur.json"
    r = cli(
        "verify", str(repo), "--check", "test", "--execute", "--baseline", "HEAD", "--evidence-out", str(cur), "--json"
    )
    assert r.code == 1
    reg = [c for c in r.json()["checks"] if c["kind"] == "regression"]
    assert reg and reg[0]["status"] == "FAIL"
    assert "test_pricing" in reg[0]["detail"] and "pre-existing" in reg[0]["detail"]

    r = cli("compare", str(cur), str(cur), "--json")
    assert r.code == 0
    assert r.json()["comparison"]["new_failures"] == []


def test_compare_cli_corrupt(cli, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert cli("compare", str(bad), str(bad)).code == 2


def test_demo_list_and_create(cli, tmp_path):
    r = cli("demo", "list", "--json")
    assert any(d["id"] == "B-api-regression" for d in r.json()["demos"])
    r = cli("demo", "create", "B", str(tmp_path))
    assert r.code == 0
    created = tmp_path / "api-regression"
    assert (created / "tests").is_dir()
    assert not list(created.rglob("__pycache__"))
    if shutil.which("git"):
        assert (created / ".git").is_dir()
    assert cli("demo", "create", "B", str(tmp_path)).code == 2  # never overwrites
    assert cli("demo", "create", "Z", str(tmp_path)).code == 2
