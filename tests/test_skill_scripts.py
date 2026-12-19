"""Run every helper script shipped inside a skill against real fixture repositories."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import copy_fixture, init_repo, needs_git
from forge.evals.engine import _serve, materialise

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"


def run_script(rel: str, *args: str, timeout: float = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SKILLS / rel), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
    )


@needs_git
def test_repo_snapshot(tmp_path):
    repo = init_repo(copy_fixture("missing-env", tmp_path))
    r = run_script("project-discovery/scripts/repo_snapshot.py", str(repo))
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    text = json.dumps(data)
    assert "fixture-not-a-real-password" not in text  # never values
    assert data  # non-empty snapshot


def test_repo_snapshot_bad_path(tmp_path):
    r = run_script("project-discovery/scripts/repo_snapshot.py", str(tmp_path / "missing"))
    assert r.returncode == 2


def test_secret_scan_finds_without_printing_values(tmp_path):
    repo = copy_fixture("leaked-secret-log", tmp_path)
    r = run_script("security-engineering/scripts/secret_scan.py", str(repo))
    assert r.returncode == 1
    assert "AKIAIOSFODNN7EXAMPLE" not in r.stdout
    assert "Winter2026fixture" not in r.stdout
    assert json.loads(r.stdout)


def test_secret_scan_clean(tmp_path):
    (tmp_path / "a.py").write_text("print('hello')\n", encoding="utf-8")
    r = run_script("security-engineering/scripts/secret_scan.py", str(tmp_path))
    assert r.returncode == 0


def test_inventory_tests(tmp_path):
    repo = copy_fixture("api-regression", tmp_path)
    (repo / "tests" / "test_skipped.py").write_text(
        "import unittest\n\n@unittest.skip('later')\nclass T(unittest.TestCase):\n    pass\n", encoding="utf-8"
    )
    r = run_script("test-engineering/scripts/inventory_tests.py", str(repo))
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert sum(data["test_files"].values()) == 2
    assert data["skip_or_focus_markers"]


@needs_git
def test_ci_inventory_flags_risky_workflow(tmp_path):
    scenario = json.loads((ROOT / "evals" / "scenarios" / "O-ci-risky.json").read_text(encoding="utf-8"))
    repo, _ = materialise(scenario, ROOT / "evals", tmp_path)
    r = run_script("ci-cd-engineering/scripts/ci_inventory.py", str(repo))
    assert r.returncode == 1, r.stdout
    data = json.loads(r.stdout)
    assert set(data["providers"]) >= {"github-actions", "gitlab-ci"}
    assert any(f["severity"] == "high" for f in data["flags"])


def test_check_docs_finds_broken_links(tmp_path):
    repo = copy_fixture("stale-docs", tmp_path)
    r = run_script("documentation-engineering/scripts/check_docs.py", str(repo))
    assert r.returncode == 1
    assert json.loads(r.stdout)["broken_links"]


def test_check_docs_on_forge_docs_is_clean():
    # Forge's own documentation must not contain broken relative links.
    r = run_script("documentation-engineering/scripts/check_docs.py", str(ROOT / "docs"))
    assert r.returncode == 0, r.stdout


def test_check_docs_whole_repo_is_clean_except_fixtures():
    # Mirrors the documentation workflow: fixtures are broken on purpose and excluded.
    r = run_script("documentation-engineering/scripts/check_docs.py", str(ROOT), "--exclude=evals/fixtures")
    assert r.returncode == 0, r.stdout


def test_check_docs_exclude_skips_only_that_directory(tmp_path):
    copy_fixture("stale-docs", tmp_path / "keep")
    copy_fixture("stale-docs", tmp_path / "skip")
    r = run_script("documentation-engineering/scripts/check_docs.py", str(tmp_path), "--exclude=skip")
    assert r.returncode == 1
    docs = {b["doc"].split("/")[0] for b in json.loads(r.stdout)["broken_links"]}
    assert docs == {"keep"}


def test_repro_consistent_and_flaky(tmp_path):
    ok = run_script("systematic-debugging/scripts/repro.py", "--runs", "2", "--", sys.executable, "-c", "pass")
    assert ok.returncode == 0, ok.stdout + ok.stderr
    flip = tmp_path / "flip.py"
    flip.write_text(
        "import pathlib,sys\np=pathlib.Path(sys.argv[1])\nn=int(p.read_text()) if p.exists() else 0\n"
        "p.write_text(str(n+1))\nsys.exit(n % 2)\n",
        encoding="utf-8",
    )
    flaky = run_script(
        "systematic-debugging/scripts/repro.py", "--runs", "2", "--", sys.executable, str(flip), str(tmp_path / "n")
    )
    assert flaky.returncode == 1, flaky.stdout


def test_repro_usage_error():
    assert run_script("systematic-debugging/scripts/repro.py").returncode == 2


@pytest.mark.parametrize(("status", "expected"), [(200, 0), (503, 1)])
def test_healthcheck_against_local_server(status, expected):
    with _serve({"/health": {"status": status, "body": "x"}}) as port:
        r = run_script(
            "deployment-engineering/scripts/healthcheck.py",
            f"http://127.0.0.1:{port}/health",
            "--retries",
            "1",
            "--delay",
            "0",
            "--timeout",
            "5",
        )
    assert r.returncode == expected, r.stdout + r.stderr
