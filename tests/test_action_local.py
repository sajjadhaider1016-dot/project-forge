"""Run the composite GitHub Action's own shell steps against two small example projects.

This exercises action.yml's real `run` and `report` scripts with the environment the runner gives
them (RUNNER_TEMP, GITHUB_OUTPUT, GITHUB_STEP_SUMMARY, inputs as env vars). It does not exercise
GitHub itself (setup-python, the marketplace download, the code-scanning upload); those are covered
by .github/workflows/action.yml on a real runner.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from conftest import needs_git

ROOT = Path(__file__).resolve().parents[1]
pytestmark = [
    needs_git,
    pytest.mark.skipif(sys.platform == "win32" or shutil.which("bash") is None, reason="the action's steps are bash"),
]


def _step_script(step_id: str) -> str:
    text = (ROOT / "action.yml").read_text(encoding="utf-8")
    block = text.split(f"- id: {step_id}\n", 1)[1]
    body = block.split("      run: |\n", 1)[1]
    lines = []
    for line in body.splitlines():
        if line.strip() and not line.startswith("        "):
            break
        lines.append(line)
    return textwrap.dedent("\n".join(lines))


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def _project(tmp: Path, *, break_it: bool) -> Path:
    repo = tmp / "project"
    (repo / "tests").mkdir(parents=True)
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0"\n\n[tool.pytest.ini_options]\ntestpaths = ["tests"]\n',
        encoding="utf-8",
    )
    (repo / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests" / "test_calc.py").write_text(
        "import sys, pathlib\nsys.path.insert(0, str(pathlib.Path(__file__).parents[1]))\n"
        "from calc import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    body = "    return a - b\n" if break_it else "    return a + b  # same behaviour\n"
    (repo / "calc.py").write_text("def add(a, b):\n" + body, encoding="utf-8")
    _git(repo, "commit", "-qam", "change")
    return repo


def _run_action(tmp: Path, repo: Path, **inputs: str) -> tuple[dict[str, str], int, Path]:
    wrapper = tmp / "forge"
    wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m forge "$@"\n', encoding="utf-8")
    wrapper.chmod(0o755)
    out_dir = tmp / "evidence"
    out_dir.mkdir()
    gh_out, summary = tmp / "gh_output", tmp / "summary.md"
    env = {
        **os.environ,
        "FORGE": str(wrapper),
        "FORGE_PYTHON": sys.executable,
        "OUT": str(out_dir),
        "RUNNER_TEMP": str(tmp),
        "GITHUB_OUTPUT": str(gh_out),
        "GITHUB_STEP_SUMMARY": str(summary),
        "IN_PATH": str(repo),
        "IN_CHECKS": inputs.get("checks", "test"),
        "IN_REPO_SCRIPTS": "false",
        "IN_BASE": "",
        "IN_BASELINE": inputs.get("baseline", "false"),
        "PR_BASE": "",
        "IN_REQUIRE": inputs.get("require", ""),
        "IN_BLOCK_ON": inputs.get("block_on", ""),
        "IN_FAIL_ON": inputs.get("fail_on", "not-ready"),
    }
    code = 0
    for step in ("run", "report"):
        # The runner's default for composite bash steps: bash --noprofile --norc -eo pipefail
        r = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", _step_script(step)],
            env=env,
            capture_output=True,
            text=True,
            timeout=300,
        )
        code = r.returncode
        if step == "run" and code != 0:
            break
    text = gh_out.read_text() if gh_out.exists() else ""
    outputs = dict(line.split("=", 1) for line in text.splitlines() if "=" in line)
    return outputs, code, out_dir


def test_step_scripts_never_interpolate_inputs():
    # Inputs reach the scripts only as environment variables, so a crafted input cannot inject shell.
    for step in ("setup", "run", "report"):
        assert "${{" not in _step_script(step), step


def test_passing_change_is_ready_and_writes_every_artifact(tmp_path):
    repo = _project(tmp_path, break_it=False)
    outputs, code, out_dir = _run_action(tmp_path, repo)
    assert outputs["verdict"] == "READY", (out_dir / "report.md").read_text()
    assert code == 0
    for name in ("inspect.json", "verify.json", "secrets.json", "review.json", "report.md", "junit.xml", "forge.sarif"):
        assert (out_dir / name).is_file(), name
    assert "READY" in (tmp_path / "summary.md").read_text()


def test_broken_change_is_not_ready_and_fails_the_step(tmp_path):
    repo = _project(tmp_path, break_it=True)
    outputs, code, out_dir = _run_action(tmp_path, repo)
    assert outputs["verdict"] == "NOT_READY"
    assert code == 1
    assert "failure" in (out_dir / "junit.xml").read_text()


def test_fail_on_never_reports_but_does_not_fail(tmp_path):
    repo = _project(tmp_path, break_it=True)
    outputs, code, _ = _run_action(tmp_path, repo, fail_on="never")
    assert outputs["verdict"] == "NOT_READY"
    assert code == 0


def test_missing_required_evidence_is_inconclusive(tmp_path):
    repo = _project(tmp_path, break_it=False)
    outputs, code, _ = _run_action(tmp_path, repo, require="test,build", fail_on="inconclusive")
    assert outputs["verdict"] == "INCONCLUSIVE"
    assert code == 1


def test_unknown_check_kind_is_rejected(tmp_path):
    repo = _project(tmp_path, break_it=False)
    _, code, _ = _run_action(tmp_path, repo, checks="test,rm -rf")
    assert code == 2
