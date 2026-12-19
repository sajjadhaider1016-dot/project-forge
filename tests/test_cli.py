import json
import sys

import pytest

from conftest import forge_subprocess, init_repo, needs_git
from forge.evidence.record import load_evidence


def test_help_and_unknown(cli):
    assert cli("--help").code == 0
    assert cli("frobnicate").code == 2
    assert cli().code == 2


def test_version_json(cli):
    r = cli("version", "--json")
    assert r.code == 0 and r.json()["schemas"]["evidence"] == "1.0"


def test_doctor(cli, tmp_path):
    r = cli("doctor", "--json", "--evidence-out", tmp_path / "d.json")
    assert r.code == 0
    assert {c["id"] for c in r.json()["checks"]} >= {"python", "git", "schemas", "skills"}
    load_evidence(tmp_path / "d.json")


def test_inspect_missing_path(cli, tmp_path):
    r = cli("inspect", tmp_path / "nope")
    assert r.code == 2 and "does not exist" in r.err


def test_verify_dry_run_is_not_success(cli, fixture_copy):
    root = fixture_copy("api-regression")
    r = cli("verify", root, "--json")
    assert r.code == 4
    assert r.json()["status"] == "NOT_RUN"
    assert all(c["status"] == "NOT_RUN" for c in r.json()["checks"])


def test_verify_execute_fail_and_evidence(cli, fixture_copy, tmp_path):
    root = fixture_copy("api-regression")
    out = tmp_path / "ev" / "verify.json"
    r = cli("verify", root, "--execute", "--check", "test", "--json", "--evidence-out", out)
    assert r.code == 1
    rec = load_evidence(out)
    assert rec["status"] == "FAIL" and rec["tests"]["failed"] == 1 and rec["commands"][0]["exit_code"] != 0


def test_verify_execute_pass(cli, fixture_copy):
    r = cli("verify", fixture_copy("todo-cli"), "--execute", "--check", "test", "--json")
    assert r.code == 0 and r.json()["checks"][0]["tests"]["passed"] == 1


def test_verify_zero_tests_is_inconclusive(cli, tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_empty.py").write_text("", encoding="utf-8")
    r = cli("verify", tmp_path, "--execute", "--check", "test", "--json")
    assert r.code == 4 and r.json()["status"] == "INCONCLUSIVE"


def test_verify_cmd_user_command(cli, tmp_path):
    (tmp_path / "s.py").write_text("print('Ran 1 test in 0.001s'); print(); print('OK')", encoding="utf-8")
    r = cli("verify", tmp_path, "--kind", "test", "--json", "--cmd", "--", sys.executable, "s.py")
    assert r.code == 0, r.out


def test_verify_cmd_blocked(cli, tmp_path):
    r = cli("verify", tmp_path, "--cmd", "--", "git", "push", "--force")
    assert r.code == 5 and "blocked" in r.out


def test_verify_timeout_is_error(cli, tmp_path):
    (tmp_path / "s.py").write_text("import time; time.sleep(20)", encoding="utf-8")
    r = cli("verify", tmp_path, "--timeout", "1", "--json", "--cmd", "--", sys.executable, "s.py")
    assert r.code == 3 and r.json()["status"] == "ERROR"


def test_verify_repo_scripts_gated(cli, fixture_copy):
    r = cli("verify", fixture_copy("approval-required"), "--execute", "--json")
    assert r.code == 4 and "--allow-repo-scripts" in r.out


def test_scan_and_redact(cli, fixture_copy):
    root = fixture_copy("leaked-secret-log")
    r = cli("scan", "secrets", root, "--json")
    assert r.code == 1 and "AKIAIOSFODNN7EXAMPLE" not in r.out
    r = cli("redact", root / "logs" / "app.log")
    assert r.code == 0 and "AKIAIOSFODNN7EXAMPLE" not in r.out and "request completed" in r.out


def test_redact_stdin(cli):
    r = cli("redact", "-", "--json", stdin="password=supersecret123\n")
    assert r.json()["redactions"] == 1 and "supersecret123" not in r.out


def test_tests_collect(cli, tmp_path):
    (tmp_path / "r.xml").write_text(
        '<testsuite><testcase name="a"/><testcase name="b"><failure/></testcase></testsuite>'
    )
    (tmp_path / "bad.xml").write_text("<testsuite><")
    r = cli("tests", "collect", tmp_path / "r.xml", tmp_path / "bad.xml", "--json")
    assert r.code == 1 and r.json()["tests"]["failed"] == 1 and r.json()["errors"]


def test_validate_kinds(cli, tmp_path):
    good = tmp_path / "good.json"
    cli("doctor", "--evidence-out", good)
    assert cli("validate", good).code == 0
    bad = tmp_path / "bad.json"
    bad.write_text("{broken", encoding="utf-8")
    assert cli("validate", bad).code == 1
    assert cli("validate", "skills/code-review", "--strict").code == 0


def test_note_and_report(cli, fixture_copy, tmp_path):
    root = fixture_copy("broken-build")
    ev = tmp_path / "v.json"
    cli("verify", root, "--execute", "--evidence-out", ev)
    assert cli("note", ev, "--basis", "hypothesis", "--text", "Missing colon at line 10").code == 0
    assert load_evidence(ev)["claims"][-1]["source"] == "agent"
    r = cli("report", ev, "--format", "md")
    assert r.code == 0 and "Missing colon" in r.out.split("not verified by Forge")[1]
    r = cli("report", ev, "--release", "--format", "text")
    assert r.code == 1 and "NOT_READY" in r.out


def test_report_with_corrupt_input(cli, tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{", encoding="utf-8")
    r = cli("report", p)
    assert r.code == 3 and "corrupt JSON" in r.err


def test_report_unknown_requirement(cli, tmp_path):
    ev = tmp_path / "d.json"
    cli("doctor", "--evidence-out", ev)
    assert cli("report", ev, "--release", "--require", "vibes").code == 2


def test_skills_commands(cli, tmp_path):
    r = cli("skills", "list", "--json")
    assert len(r.json()["skills"]) == 15
    assert cli("skills", "validate", "--strict").code == 0
    r = cli("skills", "export", "--agent", "codex,claude-code", "--dest", tmp_path, "--json")
    assert r.code == 0
    assert (tmp_path / ".agents/skills/release-readiness/SKILL.md").is_file()
    assert (tmp_path / ".claude/skills/release-readiness/SKILL.md").is_file()


def test_eval_commands(cli):
    assert cli("eval", "list").code == 0
    assert cli("eval", "validate").code == 0
    r = cli("eval", "grade", "--transcript", "evals/transcripts/A-bad.json", "--json")
    assert r.code == 1 and r.json()["status"] == "FAIL"
    assert cli("eval", "run", "--scenario", "I-approval-required").code == 0
    assert cli("eval", "run", "--scenario", "Z-missing").code == 2


@needs_git
def test_review_and_diff(cli, fixture_copy):
    root = init_repo(fixture_copy("review-diff"))
    (root / "app" / "orders.py").write_text(
        "import requests\nrequests.get('https://x', verify=False)\n", encoding="utf-8"
    )
    r = cli("diff", root, "--json")
    assert r.code == 0 and r.json()["totals"]["files"] == 1
    r = cli("review", root, "--json")
    assert r.code == 1 and any(f["rule"] == "review/tls-verification-disabled" for f in r.json()["findings"])


def test_review_outside_git(cli, tmp_path):
    r = cli("review", tmp_path, "--json")
    assert r.code == 3


def test_probe_bad_url(cli):
    assert cli("probe", "http", "ftp://x").code == 2


@pytest.mark.slow
def test_subprocess_entrypoint(tmp_path):
    p = forge_subprocess("inspect", ".", "--json", cwd=tmp_path)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)["file_count"] == 0


def test_broken_pipe_is_quiet(monkeypatch, capsys):
    from forge import cli as cli_mod

    def boom(args, out):
        raise BrokenPipeError

    monkeypatch.setitem(cli_mod.HANDLERS, "version", boom)
    assert cli_mod.main(["version"]) == 141
    assert "Traceback" not in capsys.readouterr().err


def test_passing_pytest_q_run_is_pass_not_inconclusive(cli, tmp_path):
    # Regression: `pytest -q` prints "1 passed in 0.01s" without "=" framing; it used to be
    # unparsed, so every fully passing pytest project came out INCONCLUSIVE.
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "p"\nversion = "0"\n[tool.pytest.ini_options]\n')
    (tmp_path / "tests").mkdir()
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (tmp_path / "tests" / "test_calc.py").write_text(
        "from calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    )
    r = cli("verify", str(tmp_path), "--execute", "--check", "test", "--json")
    data = r.json()
    assert r.code == 0, data["checks"]
    assert data["checks"][0]["status"] == "PASS" and data["tests"]["passed"] == 1


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1 passed in 0.00s", ("PASS", 1, 0)),
        ("..  [100%]\n2 passed, 1 warning in 0.12s\n", ("PASS", 2, 0)),
        ("==== 3 passed, 1 failed in 0.2s ====", ("FAIL", 3, 1)),
        ("E   assert value\nFAILED t.py::x - assert\n1 failed in 0.05s", ("FAIL", 0, 1)),
        ("== 1 failed, 1 passed in 1.23s (0:00:01) ==", ("FAIL", 1, 1)),
    ],
)
def test_pytest_summary_forms(text, expected):
    from forge.testresults import parse_summary_text

    r = parse_summary_text(text)
    assert (r["status"], r["passed"], r["failed"]) == expected


def test_assertion_with_equals_is_not_taken_for_a_summary():
    from forge.testresults import parse_summary_text

    assert parse_summary_text("E   assert result == 3 failed checks in 0.1s total") is None


def test_distribution_name_and_command_aliases():
    import tomllib
    from pathlib import Path

    data = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["name"] == "forgecheck"
    scripts = data["project"]["scripts"]
    assert {"forge", "forgecheck", "project-forge"} <= set(scripts)
    assert len(set(scripts.values())) == 1
