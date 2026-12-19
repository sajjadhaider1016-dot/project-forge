"""A program in the current directory or a relative PATH entry must never be picked."""

from __future__ import annotations

import os
import stat
import sys

import pytest

from forge import pathsearch
from forge.runner import run_command


def _make_prog(directory, name="fakeprog"):
    directory.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        p = directory / f"{name}.bat"
        p.write_text("@echo planted\n", encoding="utf-8")
    else:
        p = directory / name
        p.write_text("#!/bin/sh\necho planted\n", encoding="utf-8")
        p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return p


def test_current_directory_is_never_searched(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    _make_prog(repo)
    monkeypatch.chdir(repo)
    assert pathsearch.which("fakeprog", path=os.pathsep.join([".", "", "repo"])) is None


def test_absolute_path_entries_are_searched_in_order(tmp_path):
    first, second = tmp_path / "a", tmp_path / "b"
    _make_prog(second)
    found = pathsearch.which("fakeprog", path=os.pathsep.join([str(first), str(second)]))
    assert found is not None and os.path.dirname(found) == str(second)


def test_names_with_separators_are_not_searched(tmp_path):
    assert pathsearch.which("sub/fakeprog", path=str(tmp_path)) is None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX execute bit")
def test_non_executable_file_is_skipped(tmp_path):
    (tmp_path / "plain").write_text("x", encoding="utf-8")
    assert pathsearch.which("plain", path=str(tmp_path)) is None


def test_runner_does_not_run_a_planted_program_from_the_repository(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    _make_prog(repo, "fakeprog")
    monkeypatch.chdir(repo)
    monkeypatch.setenv("PATH", os.pathsep.join([".", os.environ.get("PATH", "")]))
    res = run_command(["fakeprog"], cwd=repo, enforce_policy=False)
    assert res.exit_code is None and "not found" in (res.error or "")
