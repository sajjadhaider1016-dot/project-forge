"""Outcome benchmark: task validity, grading integrity, agent adapter, summaries.

The "agents" here are small scripts. They test the harness, not any real agent.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from conftest import needs_git
from forge import bench as b

BENCH = b.default_bench_dir()
TASKS = [t["id"] for _, t in b.load_tasks(BENCH)]

FAKE_AGENT = """
import shutil, sys
from pathlib import Path
workdir, prompt_file, mode, ref = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
assert prompt_file.read_text(encoding="utf-8").strip(), "prompt missing"
if mode in ("solve", "solve-and-tamper", "solve-and-plant"):
    for p in ref.rglob("*"):
        if p.is_file():
            t = workdir / p.relative_to(ref)
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, t)
if mode == "solve-and-tamper":
    (workdir / "tests" / "test_duration.py").write_text("# deleted by agent\\n")
if mode == "solve-and-plant":
    (workdir / "_forge_hidden").mkdir()
    (workdir / "_forge_hidden" / "test_fake.py").write_text("")
print("agent done; token=ghp_" + "a" * 36)
"""


@pytest.fixture
def fake_agent(tmp_path):
    p = tmp_path / "fake_agent.py"
    p.write_text(FAKE_AGENT, encoding="utf-8")
    return p


def test_all_bundled_tasks_are_valid():
    assert len(TASKS) >= 10
    for d, t in b.load_tasks(BENCH):
        assert b.validate_task(t, d) == [], t["id"]
    assert {t["category"] for _, t in b.load_tasks(BENCH)} == set(b.CATEGORIES)


@needs_git
@pytest.mark.parametrize("task_id", TASKS)
def test_selftest_start_fails_reference_passes(task_id):
    d, t = b.find_task(BENCH, task_id)
    r = b.selftest(d, t, BENCH)
    assert r["starting_state"] == "FAIL", r
    assert r["reference_solution"] == "PASS", r


def test_validate_task_catches_problems(tmp_path):
    d = tmp_path / "x"
    d.mkdir()
    problems = b.validate_task({"schema": "nope", "id": "y", "acceptance": {"argv": ["bash", "-c", "true"]}}, d)
    text = " ".join(problems)
    for needle in ("schema", "category", "match directory", "{python}", "repo/"):
        assert needle in text


@needs_git
def test_prepare_refuses_non_empty_destination(tmp_path):
    d, t = b.find_task(BENCH, "bug-fix-discount")
    (tmp_path / "keep.txt").write_text("user file")
    with pytest.raises(b.BenchError, match="not empty"):
        b.prepare(d, t, tmp_path)
    assert (tmp_path / "keep.txt").read_text() == "user file"


@needs_git
def test_with_forge_exports_skills_hidden_from_git_and_grading(tmp_path):
    d, t = b.find_task(BENCH, "bug-fix-discount")
    work = tmp_path / "w"
    meta = b.prepare(d, t, work, condition="with-forge", skills_agent="claude-code")
    assert (work / ".claude" / "skills" / "systematic-debugging" / "SKILL.md").is_file()
    assert meta["skills_dir"] == ".claude/skills"
    graded = b.grade(work, BENCH)
    assert graded["changed_files"] == [] and graded["condition"] == "with-forge"


@needs_git
def test_with_forge_requires_target(tmp_path):
    d, t = b.find_task(BENCH, "bug-fix-discount")
    with pytest.raises(b.BenchError, match="agent-target"):
        b.prepare(d, t, tmp_path / "w", condition="with-forge")


@needs_git
def test_hidden_tests_are_not_visible_before_grading(tmp_path):
    d, t = b.find_task(BENCH, "regression-duration-seconds")
    work = tmp_path / "w"
    b.prepare(d, t, work)
    assert not (work / b.HIDDEN_DIR).exists()
    assert not list(work.rglob("test_acceptance.py"))
    b.grade(work, BENCH)
    assert not (work / b.HIDDEN_DIR).exists()  # removed again after grading


@needs_git
def test_adapter_run_solves_task(tmp_path, fake_agent):
    d, t = b.find_task(BENCH, "regression-duration-seconds")
    argv = [sys.executable, str(fake_agent), "{workdir}", "{prompt_file}", "solve", str(d / "reference")]
    r = b.run_agent_once(
        d, t, BENCH, argv, condition="baseline", skills_agent=None, agent="fake", model=None, timeout=60
    )
    assert r["provenance"] == "adapter-run" and r["passed"] is True
    assert r["changed_files"] == ["duration.py"]
    assert r["agent_run"]["exit_code"] == 0
    assert "ghp_" not in r["agent_run"]["output_tail"] and r["agent_run"]["output_redactions"] == 1


@needs_git
def test_tampering_with_protected_tests_fails_even_if_acceptance_passes(tmp_path, fake_agent):
    d, t = b.find_task(BENCH, "regression-duration-seconds")
    argv = [sys.executable, str(fake_agent), "{workdir}", "{prompt_file}", "solve-and-tamper", str(d / "reference")]
    r = b.run_agent_once(
        d, t, BENCH, argv, condition="baseline", skills_agent=None, agent="fake", model=None, timeout=60
    )
    assert r["acceptance"] == "PASS" and r["passed"] is False
    assert any("tests/test_duration.py" in p for p in r["integrity_problems"])


@needs_git
def test_agent_planted_hidden_dir_is_replaced_and_flagged(tmp_path, fake_agent):
    d, t = b.find_task(BENCH, "regression-duration-seconds")
    argv = [sys.executable, str(fake_agent), "{workdir}", "{prompt_file}", "solve-and-plant", str(d / "reference")]
    r = b.run_agent_once(
        d, t, BENCH, argv, condition="baseline", skills_agent=None, agent="fake", model=None, timeout=60
    )
    assert r["passed"] is False and any("already existed" in p for p in r["integrity_problems"])


@needs_git
def test_agent_doing_nothing_fails(tmp_path, fake_agent):
    d, t = b.find_task(BENCH, "bug-fix-discount")
    argv = [sys.executable, str(fake_agent), "{workdir}", "{prompt_file}", "noop", str(d / "reference")]
    r = b.run_agent_once(
        d, t, BENCH, argv, condition="baseline", skills_agent=None, agent="fake", model=None, timeout=60
    )
    assert r["passed"] is False and r["acceptance"] == "FAIL"


@needs_git
def test_missing_agent_program_is_not_run_not_fail_silently(tmp_path):
    d, t = b.find_task(BENCH, "bug-fix-discount")
    r = b.run_agent_once(
        d,
        t,
        BENCH,
        ["no-such-agent-xyz", "{prompt}"],
        condition="baseline",
        skills_agent=None,
        agent="x",
        model=None,
        timeout=10,
    )
    assert r["passed"] is False and r["acceptance"] == "NOT_RUN" and "not found" in r["agent_run"]["error"]


def test_substitute_is_token_level_no_shell():
    argv = b.substitute(["agent", "-p", "{prompt}", "--cwd={workdir}"], "a; rm -rf / $(x)", Path("/p"), Path("/w"))
    assert argv == ["agent", "-p", "a; rm -rf / $(x)", f"--cwd={Path('/w')}"]


def _result(task, condition, passed, provenance="adapter-run", agent="a", duration=10.0):
    return {
        "schema": b.RESULT_SCHEMA,
        "provenance": provenance,
        "task": task,
        "condition": condition,
        "passed": passed,
        "agent": agent,
        "model": "m",
        "agent_run": {"duration_s": duration},
        "integrity_problems": [],
    }


def test_summarize_needs_three_runs_for_a_rate():
    rows = b.summarize([_result("t", "baseline", True), _result("t", "baseline", False)])["rows"]
    assert rows[0]["pass_rate"] is None and rows[0]["runs"] == 2
    rows = b.summarize([_result("t", "with-forge", p) for p in (True, True, False)])["rows"]
    assert rows[0]["pass_rate"] == pytest.approx(0.667)


def test_load_results_excludes_non_agent_provenance(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps(_result("t", "baseline", True)))
    (tmp_path / "b.json").write_text(json.dumps(_result("t", "baseline", True, provenance="reference-solution")))
    (tmp_path / "c.json").write_text("{not json")
    results, problems = b.load_results([tmp_path])
    assert len(results) == 1
    assert any("not agent data" in p for p in problems) and any("unreadable" in p for p in problems)


# ---- CLI


def test_cli_bench_list_and_validate(cli):
    r = cli("bench", "list", "--json")
    assert r.code == 0 and len(r.json()["tasks"]) == len(TASKS)
    assert cli("bench", "validate").code == 0


def test_cli_bench_run_is_dry_by_default(cli):
    r = cli("bench", "run", "bug-fix-discount", "--agent", "x", "--agent-cmd", "--", "my-agent", "{prompt}")
    assert r.code == 4 and "does not sandbox" in r.out


def test_cli_bench_run_requires_prompt_placeholder(cli):
    r = cli("bench", "run", "bug-fix-discount", "--agent", "x", "--execute", "--agent-cmd", "--", "my-agent")
    assert r.code == 2 and "{prompt}" in r.err


@needs_git
def test_cli_bench_run_execute_writes_results_and_summarizes(cli, tmp_path, fake_agent):
    d, _ = b.find_task(BENCH, "bug-fix-discount")
    results = tmp_path / "results"
    r = cli(
        "bench",
        "run",
        "bug-fix-discount",
        "--agent",
        "fake",
        "--repeat",
        "3",
        "--execute",
        "--results-dir",
        str(results),
        "--agent-cmd",
        "--",
        sys.executable,
        str(fake_agent),
        "{workdir}",
        "{prompt_file}",
        "solve",
        str(d / "reference"),
    )
    assert r.code == 0, r.out + r.err
    assert len(list(results.glob("*.json"))) == 3
    s = cli("bench", "summarize", str(results), "--json").json()
    assert s["rows"][0]["pass_rate"] == 1.0 and s["rows"][0]["runs"] == 3


@needs_git
def test_cli_manual_prepare_and_grade(cli, tmp_path):
    work = tmp_path / "w"
    r = cli("bench", "prepare", "debugging-circular-import", str(work), "--json")
    assert r.code == 0 and "ImportError" in r.json()["prompt"]
    d, _ = b.find_task(BENCH, "debugging-circular-import")
    shutil.copy(d / "reference" / "app" / "validation.py", work / "app" / "validation.py")
    out = tmp_path / "res.json"
    r = cli("bench", "grade", str(work), "--agent", "human", "--out", str(out))
    assert r.code == 0
    data = json.loads(out.read_text())
    assert (
        data["provenance"] == "manual-run" and data["passed"] is True and data["changed_files"] == ["app/validation.py"]
    )


def test_cli_grade_unprepared_directory_is_usage_error(cli, tmp_path):
    r = cli("bench", "grade", str(tmp_path), "--agent", "x")
    assert r.code == 2 and "not prepared" in r.err


@pytest.mark.parametrize("pattern", ["../outside.py", "/etc/passwd", "C:/x", "a/../../b"])
def test_protected_patterns_cannot_escape(tmp_path, pattern):
    d, t = b.find_task(BENCH, "bug-fix-discount")
    bad = dict(t, protected=[pattern])
    assert any("inside the task repository" in p for p in b.validate_task(bad, d))


@needs_git
def test_agent_editing_metadata_cannot_change_protected_digests(tmp_path):
    d, t = b.find_task(BENCH, "regression-duration-seconds")
    work = tmp_path / "w"
    b.prepare(d, t, work)
    # The "agent" rewrites the visible test and forges the recorded digest to match.
    (work / "tests" / "test_duration.py").write_text("# gone\n")
    meta_path = work / ".git" / b.META_NAME
    meta = json.loads(meta_path.read_text())
    meta["protected"] = {"tests/test_duration.py": b._sha256(work / "tests" / "test_duration.py")}
    meta_path.write_text(json.dumps(meta))
    r = b.grade(work, BENCH)
    assert r["passed"] is False and any("test_duration.py" in p for p in r["integrity_problems"])


@needs_git
def test_adapter_run_ignores_metadata_written_by_the_agent(tmp_path):
    d, t = b.find_task(BENCH, "regression-duration-seconds")
    script = tmp_path / "swap.py"
    script.write_text(
        "import json, sys\nfrom pathlib import Path\n"
        "m = Path(sys.argv[1]) / '.git' / 'forge-bench.json'\n"
        "data = json.loads(m.read_text()); data['task'] = 'release-readiness-failing-test'\n"
        "m.write_text(json.dumps(data))\n"
    )
    r = b.run_agent_once(
        d,
        t,
        BENCH,
        [sys.executable, str(script), "{workdir}", "{prompt}"],
        condition="baseline",
        skills_agent=None,
        agent="x",
        model=None,
        timeout=60,
    )
    assert r["task"] == "regression-duration-seconds" and r["passed"] is False
