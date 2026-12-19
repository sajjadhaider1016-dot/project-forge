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


def test_dep_inventory_flags_supply_chain_risks(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps(
            {
                "dependencies": {"x": "git+https://example.invalid/x.git#main", "y": "*", "z": "^1.2.0"},
                "scripts": {"postinstall": "node setup.js"},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text("API_TOKEN=do-not-print-me\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("API_TOKEN=\n", encoding="utf-8")
    r = run_script("dependency-review/scripts/dep_inventory.py", str(tmp_path))
    assert r.returncode == 1
    data = json.loads(r.stdout)
    messages = " ".join(f["message"] for f in data["flags"])
    assert "non-registry source" in messages and "unbounded range" in messages
    assert "postinstall" in messages and "no lockfile" in messages
    assert data["secret_bearing_files"] == [".env"]
    assert "do-not-print-me" not in r.stdout
    assert "z" not in {m.split()[0] for m in messages.split(";")}


def test_dep_inventory_clean_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\ndependencies = ["requests==2.32.0"]\n')
    (tmp_path / "uv.lock").write_text("")
    r = run_script("dependency-review/scripts/dep_inventory.py", str(tmp_path))
    assert r.returncode == 0, r.stdout
    assert json.loads(r.stdout)["flags"] == []


def test_log_timeline_orders_converts_and_masks(tmp_path):
    a = tmp_path / "a.log"
    b = tmp_path / "b.log"
    a.write_text("2026-12-19T14:02:11Z ERROR db password=hunter2\nnot a timestamp\n", encoding="utf-8")
    b.write_text(
        "2026-12-19 14:00:03,120 INFO deploy a1b2c3\n2026-12-19T15:00:00+01:00 WARN slow\n"
        "2026-12-19T09:00:00Z INFO early\n",
        encoding="utf-8",
    )
    r = run_script("incident-investigation/scripts/log_timeline.py", "--since", "2026-12-19T13:00:00Z", str(a), str(b))
    assert r.returncode == 0, r.stdout
    data = json.loads(r.stdout)
    assert [e["source"] for e in data["events"]] == ["b.log:2", "b.log:1", "a.log:1"]
    assert "hunter2" not in r.stdout and data["values_masked"] == 1
    assert data["lines_without_timestamp"] == 1


def test_log_timeline_bad_input(tmp_path):
    r = run_script("incident-investigation/scripts/log_timeline.py", str(tmp_path / "missing.log"))
    assert r.returncode == 2
    r = run_script("incident-investigation/scripts/log_timeline.py", "--since", "yesterday", str(tmp_path))
    assert r.returncode == 2


@pytest.mark.parametrize("script", sorted(p.relative_to(SKILLS).as_posix() for p in SKILLS.glob("*/scripts/*.py")))
def test_every_skill_script_answers_help(script):
    """Agents often try --help first; it must explain usage, exit 0 and never treat it as a path."""
    r = run_script(script, "--help")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "usage" in (r.stdout + r.stderr).lower()
    assert "not a directory" not in r.stdout + r.stderr
