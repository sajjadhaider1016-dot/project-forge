import json

import pytest

from forge.evidence.record import Evidence, EvidenceLoadError, load_evidence, write_evidence
from forge.evidence.schema import SchemaError, _check_schema, load_schema, validate
from forge.states import Status


def test_minimal_record_is_valid(tmp_path):
    ev = Evidence("unit-test")
    ev.check("c1", "a check", Status.PASS, kind="test")
    rec = ev.to_dict()
    assert validate(rec, load_schema("evidence-1.0.json")) == []
    write_evidence(rec, tmp_path / "e.json")
    assert load_evidence(tmp_path / "e.json")["status"] == "PASS"


def test_invalid_record_refused(tmp_path):
    rec = Evidence("x").to_dict()
    rec["status"] = "MOSTLY_OK"
    with pytest.raises(ValueError):
        write_evidence(rec, tmp_path / "e.json")
    assert not (tmp_path / "e.json").exists()


def test_corrupt_json_reports_location(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text('{"schema": "forge.evidence",', encoding="utf-8")
    with pytest.raises(EvidenceLoadError, match="corrupt JSON at line 1"):
        load_evidence(p)


def test_wrong_schema_version(tmp_path):
    rec = Evidence("x").to_dict()
    rec["schema_version"] = "9.9"
    p = tmp_path / "e.json"
    p.write_text(json.dumps(rec), encoding="utf-8")
    with pytest.raises(EvidenceLoadError, match="unsupported evidence schema_version"):
        load_evidence(p)


def test_not_evidence(tmp_path):
    p = tmp_path / "e.json"
    p.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(EvidenceLoadError):
        load_evidence(p)


def test_validator_types_and_enum():
    schema = {
        "type": "object",
        "required": ["a"],
        "additionalProperties": False,
        "properties": {"a": {"type": "integer", "minimum": 1}, "b": {"enum": ["x"]}},
    }
    assert validate({"a": 2}, schema) == []
    assert validate({"a": True}, schema)  # bool is not an integer
    assert validate({"a": 0}, schema)
    assert validate({"a": 1, "b": "y"}, schema)
    assert validate({"a": 1, "c": 1}, schema)
    assert validate({}, schema)


def test_unsupported_keyword_rejected():
    with pytest.raises(SchemaError):
        _check_schema({"type": "string", "format": "email"})


def test_no_pass_without_checks():
    assert Evidence("x").status == Status.NOT_RUN


def test_errors_prevent_pass():
    ev = Evidence("x")
    ev.check("a", "a", Status.PASS)
    ev.errors.append("boom")
    assert ev.status == Status.ERROR


def test_secret_in_command_output_never_written(tmp_path):
    token = "ghp_" + "Z" * 36
    ev = Evidence("verify")
    ev.commands.append({"argv": ["x"], "status": "FAIL", "stdout_tail": f"export TOKEN={token}"})
    ev.claim("observed", f"saw {token}", source="agent")
    p = tmp_path / "e.json"
    write_evidence(ev.to_dict(), p)
    text = p.read_text(encoding="utf-8")
    assert token not in text
    assert json.loads(text)["redaction"]["count"] >= 2


def test_home_directory_not_recorded(tmp_path, monkeypatch):
    home = tmp_path / "home" / "alice"
    home.mkdir(parents=True)
    monkeypatch.setattr("pathlib.Path.home", lambda: home)
    ev = Evidence("x", command_line=["inspect", str(home / "proj")])
    rec = ev.to_dict()
    assert "alice" not in json.dumps(rec)
    assert rec["tool"]["command"][1].startswith("~")


def test_claim_basis_validated():
    with pytest.raises(ValueError):
        Evidence("x").claim("vibes", "trust me")
