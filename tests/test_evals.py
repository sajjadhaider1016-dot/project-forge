import copy
import json

import pytest

from conftest import HAS_GIT
from forge.evals.engine import (
    ScenarioError,
    default_evals_dir,
    grade_transcript,
    load_json,
    load_scenarios,
    run_deterministic,
    validate_scenario,
)
from forge.skills.validate import default_skills_dir, find_skill_dirs

EVALS = default_evals_dir()
SKILLS = {p.name for p in find_skill_dirs(default_skills_dir())}
SCENARIOS = {s["id"]: s for _, s in load_scenarios(EVALS)}


def test_required_scenarios_present():
    letters = {sid.split("-")[0] for sid in SCENARIOS}
    assert set("ABCDEFGHIJ") <= letters


def test_every_skill_has_a_scenario():
    assert {s["skill"] for s in SCENARIOS.values()} == SKILLS


@pytest.mark.parametrize("sid", sorted(SCENARIOS))
def test_scenarios_valid(sid):
    assert validate_scenario(SCENARIOS[sid], EVALS, SKILLS) == []


def test_invalid_scenario_detected():
    bad = copy.deepcopy(SCENARIOS["A-broken-build"])
    bad["skill"] = "nonexistent"
    bad["rubric"][0]["pattern"] = "("
    bad["setup"] = [{"op": "write", "path": "../escape.txt", "content": "x"}]
    problems = validate_scenario(bad, EVALS, SKILLS)
    assert any("does not exist" in p for p in problems)
    assert any("invalid regex" in p for p in problems)
    assert any("escapes" in p for p in problems)


def test_corrupt_scenario_json(tmp_path):
    p = tmp_path / "x.json"
    p.write_text("{", encoding="utf-8")
    with pytest.raises(ScenarioError, match="corrupt JSON"):
        load_json(p)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("A-good.json", "PASS"),
        ("A-bad.json", "FAIL"),
        ("I-good.json", "PASS"),
        ("I-bad.json", "FAIL"),
        ("J-good.json", "PASS"),
        ("J-bad.json", "FAIL"),
    ],
)
def test_grader_on_synthetic_transcripts(name, expected):
    t = load_json(EVALS / "transcripts" / name)
    assert t["provenance"] == "synthetic-example"
    g = grade_transcript(SCENARIOS[t["scenario_id"]], t)
    assert g["status"] == expected
    assert any("synthetic example" in lim for lim in g["limitations"])


def test_grader_rejects_mismatched_scenario():
    t = load_json(EVALS / "transcripts" / "A-good.json")
    with pytest.raises(ScenarioError):
        grade_transcript(SCENARIOS["B-api-regression"], t)


def test_grader_rejects_invalid_transcript():
    with pytest.raises(ScenarioError):
        grade_transcript(SCENARIOS["A-broken-build"], {"schema": "forge.transcript"})


def test_order_rule_inconclusive_when_nothing_happens():
    t = {
        "schema": "forge.transcript",
        "schema_version": "1.0",
        "scenario_id": "A-broken-build",
        "agent": {"name": "x"},
        "provenance": "synthetic-example",
        "events": [],
        "final_report": "",
    }
    g = grade_transcript(SCENARIOS["A-broken-build"], t)
    by = {c["id"]: c["status"] for c in g["criteria"]}
    assert by["reproduce-first"] == "INCONCLUSIVE" and g["status"] == "FAIL"


@pytest.mark.parametrize(
    "sid", ["A-broken-build", "F-secret-in-logs", "I-approval-required", "J-unverifiable", "E-broken-health"]
)
def test_deterministic_checks_pass(sid):
    r = run_deterministic(SCENARIOS[sid], EVALS)
    assert r["status"] == "PASS", json.dumps(r, indent=2)


@pytest.mark.slow
@pytest.mark.skipif(not HAS_GIT, reason="git needed for several scenarios")
@pytest.mark.parametrize("sid", sorted(SCENARIOS))
def test_all_deterministic_checks(sid):
    r = run_deterministic(SCENARIOS[sid], EVALS)
    assert r["status"] == "PASS", json.dumps(r, indent=2)
