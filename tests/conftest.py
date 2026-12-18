from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
FIXTURES = ROOT / "evals" / "fixtures"
sys.path.insert(0, str(SRC))

from forge.cli import main  # noqa: E402

HAS_GIT = shutil.which("git") is not None
needs_git = pytest.mark.skipif(not HAS_GIT, reason="git not installed")


def pytest_collection_modifyitems(config, items):
    if os.environ.get("FORGE_NETWORK_TESTS") == "1":
        return
    skip = pytest.mark.skip(reason="network test; set FORGE_NETWORK_TESTS=1")
    for item in items:
        if "network" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _forge_python(monkeypatch):
    # Fixture projects run with the interpreter executing the tests.
    monkeypatch.setenv("FORGE_PYTHON", sys.executable)
    monkeypatch.setenv("NO_COLOR", "1")


class CLIResult:
    def __init__(self, code: int, out: str, err: str) -> None:
        self.code, self.out, self.err = code, out, err

    def json(self):
        return json.loads(self.out)


@pytest.fixture
def cli(capsys, monkeypatch):
    """Run forge in-process: cli("inspect", path, "--json")."""

    def run(*args: str, cwd: Path | None = None, stdin: str | None = None) -> CLIResult:
        if cwd is not None:
            monkeypatch.chdir(cwd)
        if stdin is not None:
            import io

            monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
        capsys.readouterr()
        code = main([str(a) for a in args])
        captured = capsys.readouterr()
        return CLIResult(code, captured.out, captured.err)

    return run


def forge_subprocess(
    *args: str, cwd: Path, env: dict | None = None, timeout: float = 120
) -> subprocess.CompletedProcess:
    e = {**os.environ, "PYTHONPATH": str(SRC), "FORGE_PYTHON": sys.executable, "NO_COLOR": "1", **(env or {})}
    return subprocess.run(
        [sys.executable, "-m", "forge", *args],
        cwd=cwd,
        env=e,
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def copy_fixture(name: str, dest: Path) -> Path:
    target = dest / name
    shutil.copytree(FIXTURES / name, target)
    return target


def git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.invalid",
    }
    res = subprocess.run(["git", *args], cwd=repo, env=env, capture_output=True, text=True, check=True)
    return res.stdout


def init_repo(repo: Path) -> Path:
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "commit.gpgsign", "false")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "init")
    return repo


@pytest.fixture
def fixture_copy(tmp_path):
    return lambda name: copy_fixture(name, tmp_path)
