import os
import sys
from pathlib import Path

import pytest

from forge.runner import DEFAULT_POLICY, ExecutionPolicy, check_policy, run_command

PY = sys.executable


def script(tmp_path: Path, body: str) -> str:
    p = tmp_path / "s.py"
    p.write_text(body, encoding="utf-8")
    return str(p)


def test_success_and_exit_code(tmp_path):
    r = run_command([PY, script(tmp_path, "print('hi')")], tmp_path)
    assert r.ok and r.exit_code == 0 and "hi" in r.stdout


def test_nonzero_exit(tmp_path):
    r = run_command([PY, script(tmp_path, "import sys; sys.exit(3)")], tmp_path)
    assert r.exit_code == 3 and not r.ok and r.error is None


def test_timeout_kills_process(tmp_path):
    r = run_command([PY, script(tmp_path, "import time; time.sleep(30)")], tmp_path, timeout=1)
    assert r.timed_out and r.error and "timed out" in r.error
    assert r.duration_s is not None and r.duration_s < 20


def test_timeout_kills_children(tmp_path):
    child = tmp_path / "child.py"
    child.write_text("import time; time.sleep(30)", encoding="utf-8")
    parent = script(
        tmp_path, f"import subprocess, sys, time; subprocess.Popen([sys.executable, {str(child)!r}]); time.sleep(30)"
    )
    r = run_command([PY, parent], tmp_path, timeout=1)
    assert r.timed_out


def test_output_cap_keeps_tail(tmp_path):
    r = run_command([PY, script(tmp_path, "print('A'*500000); print('THE-END')")], tmp_path, max_output=1000)
    assert r.stdout_truncated and "THE-END" in r.stdout and len(r.stdout) <= 1000


def test_missing_program(tmp_path):
    r = run_command(["definitely-not-a-real-program-xyz"], tmp_path)
    assert r.error and "not found" in r.error and r.exit_code is None


def test_missing_cwd(tmp_path):
    r = run_command([PY, "-V"], tmp_path / "nope")
    assert r.error and "does not exist" in r.error


def test_no_shell_interpretation(tmp_path):
    marker = tmp_path / "pwned"
    r = run_command(
        [PY, script(tmp_path, "import sys; print(sys.argv[1:])"), f"; touch {marker}", "$(whoami)", "&& echo x"],
        tmp_path,
    )
    assert r.exit_code == 0
    assert not marker.exists()
    assert "$(whoami)" in r.stdout


def test_unicode_output(tmp_path):
    r = run_command([PY, script(tmp_path, "print('héllo – 世界')")], tmp_path)
    assert "世界" in r.stdout


def test_spaces_and_unicode_in_cwd(tmp_path):
    d = tmp_path / "dir with spaces ü"
    d.mkdir()
    r = run_command([PY, script(d, "import os; print(os.getcwd())")], d)
    assert r.exit_code == 0 and "spaces" in r.stdout


def test_blocked_command_is_not_executed(tmp_path):
    r = run_command(["git", "push", "origin", "main"], tmp_path)
    assert r.blocked and r.exit_code is None


@pytest.mark.parametrize(
    "argv",
    [
        ["rm", "-rf", "/"],
        ["RM.EXE", "x"],
        ["sudo", "ls"],
        ["git", "push"],
        ["git", "-C", ".", "push", "--force"],
        ["git", "reset", "--hard"],
        ["git", "clean", "-fdx"],
        ["git", "checkout", "--", "."],
        ["git", "stash"],
        ["git", "branch", "-D", "main"],
        ["git", "config", "user.name", "x"],
        ["git", "remote", "add", "x", "y"],
        ["npm", "publish"],
        ["npm", "run", "publish:prod"],
        ["twine", "upload", "dist/*"],
        ["cargo", "publish"],
        ["docker", "push", "img"],
        ["docker", "compose", "down"],
        ["kubectl", "apply", "-f", "x"],
        ["kubectl", "delete", "ns", "prod"],
        ["helm", "upgrade", "x"],
        ["terraform", "apply"],
        ["terraform", "destroy"],
        ["aws", "s3", "rm", "s3://b"],
        ["gcloud", "run", "deploy"],
        ["vercel", "--prod"],
        ["pip", "install", "x"],
        ["python", "-m", "pip", "install", "x"],
        ["py", "-m", "pip", "install", "x"],
        ["npm", "install"],
        ["npm", "ci"],
        ["npx", "-y", "x"],
        ["bash", "-c", "echo hi"],
        ["sh", "-c", "x"],
        ["cmd", "/c", "dir"],
        ["powershell", "-Command", "x"],
        ["pwsh", "-EncodedCommand", "x"],
        ["python", "-c", "print(1)"],
        ["node", "-e", "1"],
        ["curl", "https://x"],
        ["wget", "x"],
        ["ssh", "host"],
        ["gh", "release", "create"],
        ["gh", "pr", "merge"],
        ["", "x"],
    ],
)
def test_policy_blocks(argv):
    assert check_policy(argv) is not None


@pytest.mark.parametrize(
    "argv",
    [
        ["python", "-m", "pytest", "-q"],
        ["python", "-m", "unittest", "discover"],
        ["npm", "run", "test"],
        ["go", "test", "./..."],
        ["cargo", "test"],
        ["git", "status"],
        ["git", "-c", "core.quotepath=false", "diff", "HEAD"],
        ["git", "log", "-1"],
        ["git", "branch", "--show-current"],
        ["git", "remote", "-v"],
        ["git", "config", "--get", "x"],
        ["bash", "scripts/test.sh"],
        ["make", "test"],
        ["ruff", "check", "."],
        ["dotnet", "test"],
        ["docker", "build", "."],
    ],
)
def test_policy_allows(argv):
    assert check_policy(argv) is None


def test_install_allowed_with_policy_flag():
    assert check_policy(["pip", "install", "x"], ExecutionPolicy(allow_install=True)) is None
    assert check_policy(["pip", "install", "x"], DEFAULT_POLICY) is not None


def test_publish_never_allowed_even_with_flags():
    pol = ExecutionPolicy(allow_install=True, allow_network_tools=True, allow_production=True)
    assert check_policy(["npm", "publish"], pol) is not None
    assert check_policy(["rm", "-rf", "x"], pol) is not None


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission semantics")
def test_permission_denied_executable(tmp_path):
    exe = tmp_path / "noexec.sh"
    exe.write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
    exe.chmod(0o644)
    r = run_command([str(exe)], tmp_path)
    assert r.error and ("permission" in r.error.lower() or "could not start" in r.error)


def test_python_children_do_not_write_bytecode(tmp_path):
    (tmp_path / "mod.py").write_text("X = 1\n", encoding="utf-8")
    res = run_command([sys.executable, "-c", "import mod"], tmp_path, enforce_policy=False)
    assert res.ok, res.stderr
    assert not (tmp_path / "__pycache__").exists()
