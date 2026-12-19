"""JUnit, SARIF and GitHub annotation output, configuration, and the configurable release gate."""

from __future__ import annotations

import json
from xml.etree import ElementTree as ET

import pytest

from forge.config import ConfigError, load_config
from forge.evidence.ci_formats import render_github, render_junit, render_sarif
from forge.evidence.record import Evidence, write_evidence
from forge.evidence.report import release_verdict
from forge.states import Status


def ev(op, checks=(), findings=()):
    e = Evidence(op)
    for i, (kind, status, detail) in enumerate(checks):
        e.check(f"c{i}", f"{kind} check", Status(status), detail, kind=kind)
    e.findings = list(findings)
    return e.to_dict()


def finding(sev="high", file="app/db.py", line=12, title="SQL built from user input"):
    return {
        "id": f"f-{sev}",
        "rule": "sql-string-building",
        "severity": sev,
        "title": title,
        "file": file,
        "line": line,
        "remediation": "use parameters",
        "category": "security",
    }


ALL_STATES = [
    ("test", "PASS", "3 passed"),
    ("lint", "FAIL", "2 errors"),
    ("build", "ERROR", "compiler missing"),
    ("typecheck", "NOT_RUN", "dry run"),
    ("regression", "INCONCLUSIVE", "names unknown"),
]


def test_junit_never_reports_unexecuted_checks_as_passed():
    xml = render_junit([ev("verify", ALL_STATES)])
    root = ET.fromstring(xml)
    assert root.get("tests") == "5"
    assert root.get("failures") == "1" and root.get("errors") == "1" and root.get("skipped") == "2"
    cases = {c.get("name"): c for c in root.iter("testcase")}
    assert list(cases["test check"]) == []  # only PASS has no child element
    assert cases["typecheck check"].find("skipped").get("message").startswith("NOT_RUN")
    assert cases["regression check"].find("skipped").get("message").startswith("INCONCLUSIVE")


def test_junit_release_verdict_and_control_characters():
    records = [ev("verify", [("test", "FAIL", "bad\x00byte\x1b[31m")])]
    verdict = release_verdict(records, ["test"])
    root = ET.fromstring(render_junit(records, verdict))  # must parse: control chars removed
    release = next(s for s in root.iter("testsuite") if s.get("name") == "forge.release")
    assert release.find("testcase/failure").get("message") == "NOT_READY"


def test_sarif_levels_locations_and_rules():
    records = [ev("review", findings=[finding("critical"), finding("medium", line=None), finding("low", file=None)])]
    sarif = json.loads(render_sarif(records))
    assert sarif["version"] == "2.1.0"
    run = sarif["runs"][0]
    assert [r["level"] for r in run["results"]] == ["error", "warning", "note"]
    assert run["results"][0]["locations"][0]["physicalLocation"]["region"]["startLine"] == 12
    assert "region" not in run["results"][1]["locations"][0]["physicalLocation"]
    assert "locations" not in run["results"][2]
    assert [r["id"] for r in run["tool"]["driver"]["rules"]] == ["sql-string-building"]


def test_sarif_with_no_findings_is_valid_and_empty():
    sarif = json.loads(render_sarif([ev("verify", ALL_STATES)]))
    assert sarif["runs"][0]["results"] == []


def test_github_annotations_escape_workflow_command_injection():
    evil = finding(title="x\n::add-mask::secret\n::set-output name=a::b", file="a,b:c.py")
    out = render_github([ev("review", findings=[evil])])
    assert len(out.splitlines()) == 1  # newlines in evidence cannot start a new command
    assert "%0A::add-mask::" in out
    assert "file=a%2Cb%3Ac.py" in out


def test_github_annotations_skip_pass_and_flag_others():
    out = render_github([ev("verify", ALL_STATES)])
    assert "test check" not in out
    assert out.count("::error ") == 2 and out.count("::warning ") == 2


# ---- configurable release gate


def test_block_on_medium_blocks_medium_findings():
    records = [ev("verify", [("test", "PASS", "")]), ev("review", [("review", "PASS", "")], [finding("medium")])]
    assert release_verdict(records, ["test", "review"])["verdict"] == "READY"
    strict = release_verdict(records, ["test", "review"], block_on="medium")
    assert strict["verdict"] == "NOT_READY" and strict["policy"]["block_on"] == "medium"


def test_block_on_critical_lets_high_through_but_records_policy():
    records = [ev("verify", [("test", "PASS", "")]), ev("review", [("review", "PASS", "")], [finding("high")])]
    v = release_verdict(records, ["test"], block_on="critical", policy_source="forge.toml")
    assert v["verdict"] == "READY" and v["policy"] == {
        "require": ["test"],
        "block_on": "critical",
        "source": "forge.toml",
    }


def test_empty_requirements_cannot_make_anything_ready():
    with pytest.raises(ValueError, match="at least one requirement"):
        release_verdict([], [])


# ---- configuration


def test_config_from_forge_toml(tmp_path):
    (tmp_path / "forge.toml").write_text(
        '[release]\nrequire = ["test", "lint"]\nblock_on = "medium"\n[verify]\nchecks = ["test"]\n', encoding="utf-8"
    )
    cfg = load_config(tmp_path)
    assert (cfg.source, cfg.require, cfg.block_on, cfg.checks) == ("forge.toml", ["test", "lint"], "medium", ["test"])


def test_config_from_pyproject_and_unknown_keys_warn(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[tool.forge.release]\nrequire = ["test"]\ncommand = "rm -rf /"\n[tool.forge.hooks]\nx = 1\n', encoding="utf-8"
    )
    cfg = load_config(tmp_path)
    assert cfg.require == ["test"]
    assert any("release.command" in w for w in cfg.warnings) and any("[hooks]" in w for w in cfg.warnings)


@pytest.mark.parametrize(
    "body",
    [
        "[release]\nrequire = []\n",
        '[release]\nrequire = ["deploy"]\n',
        '[release]\nblock_on = "info"\n',
        '[verify]\nchecks = ["test", "publish"]\n',
        "[release]\nrequire = 'test'\n",
        "not toml = = =\n",
    ],
)
def test_invalid_config_is_rejected(tmp_path, body):
    (tmp_path / "forge.toml").write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(tmp_path)


def test_no_config_is_empty(tmp_path):
    assert load_config(tmp_path).source is None


# ---- CLI wiring


def _write(tmp_path, records):
    paths = []
    for i, r in enumerate(records):
        p = tmp_path / f"e{i}.json"
        write_evidence(r, p)
        paths.append(str(p))
    return paths


def test_cli_report_formats(cli, tmp_path):
    files = _write(tmp_path, [ev("verify", [("test", "FAIL", "1 failed")]), ev("review", findings=[finding()])])
    r = cli("report", *files, "--format", "junit")
    assert r.code == 0 and ET.fromstring(r.out).get("failures") == "1"
    r = cli("report", *files, "--format", "sarif")
    assert json.loads(r.out)["runs"][0]["results"][0]["level"] == "error"
    r = cli("report", *files, "--format", "github", "--release", "--require", "test")
    assert r.code == 1 and "::error title=forge release verdict NOT_READY" in r.out


def test_cli_report_uses_project_config_and_flags_override(cli, tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "forge.toml").write_text('[release]\nrequire = ["test"]\nblock_on = "critical"\n', encoding="utf-8")
    files = _write(tmp_path, [ev("verify", [("test", "PASS", "")]), ev("review", findings=[finding("high")])])
    r = cli("report", *files, "--release", "--project", str(proj), "--format", "json")
    v = r.json()["verdict"]
    assert r.code == 0 and v["verdict"] == "READY" and v["policy"]["source"].startswith("forge.toml")
    r = cli("report", *files, "--release", "--project", str(proj), "--block-on", "high", "--format", "json")
    assert r.code == 1 and r.json()["verdict"]["policy"]["source"] == "forge.toml: release.require, --block-on"


def test_cli_invalid_config_is_a_usage_error(cli, tmp_path):
    (tmp_path / "forge.toml").write_text("[release]\nrequire = []\n", encoding="utf-8")
    files = _write(tmp_path, [ev("verify", [("test", "PASS", "")])])
    r = cli("report", *files, "--release", "--project", str(tmp_path))
    assert r.code == 2 and "invalid configuration" in r.err


def test_verify_uses_config_checks(cli, tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname="x"\n[tool.forge.verify]\nchecks=["build"]\n')
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("def test_a():\n    pass\n")
    r = cli("verify", str(tmp_path), "--json")
    data = r.json()
    assert [c["id"].split(":")[0] for c in data["commands"]] == ["build"]
    assert any("checks selected by pyproject.toml" in c["text"] for c in data["claims"])


def test_symlinked_config_is_ignored(tmp_path):
    outside = tmp_path / "outside.toml"
    outside.write_text('[release]\nrequire = ["test"]\nblock_on = "critical"\n', encoding="utf-8")
    proj = tmp_path / "proj"
    proj.mkdir()
    try:
        (proj / "forge.toml").symlink_to(outside)
    except OSError:
        pytest.skip("symlinks not permitted")
    assert load_config(proj).source is None


def test_oversized_config_is_rejected(tmp_path):
    (tmp_path / "forge.toml").write_text("# " + "x" * (300 * 1024) + "\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="unreadable"):
        load_config(tmp_path)
