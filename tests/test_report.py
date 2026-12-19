from forge.evidence.record import Evidence
from forge.evidence.report import release_verdict, render_markdown, render_text
from forge.states import Status


def ev(op, checks=(), findings=(), claims=(), errors=()):
    e = Evidence(op)
    for i, (kind, status) in enumerate(checks):
        e.check(f"c{i}", f"{kind} check", Status(status), kind=kind)
    e.findings = list(findings)
    for basis, text, source in claims:
        e.claim(basis, text, source=source)
    e.errors = list(errors)
    return e.to_dict()


def scan(status="PASS"):
    return ev("scan-secrets", [("secrets", status)])


def review(status="PASS", findings=()):
    return ev("review", [("review", status)], findings)


def test_ready_only_with_full_evidence():
    v = release_verdict([ev("verify", [("test", "PASS")]), scan(), review()])
    assert v["verdict"] == "READY"


def test_missing_tests_inconclusive():
    v = release_verdict([scan(), review()])
    assert v["verdict"] == "INCONCLUSIVE" and v["requirements"]["test"] == "NOT_RUN"


def test_not_run_test_inconclusive():
    v = release_verdict([ev("verify", [("test", "NOT_RUN")]), scan(), review()])
    assert v["verdict"] == "INCONCLUSIVE"


def test_failing_check_not_ready():
    v = release_verdict([ev("verify", [("test", "PASS"), ("build", "FAIL")]), scan(), review()])
    assert v["verdict"] == "NOT_READY" and any("build" in b for b in v["blockers"])


def test_high_finding_blocks():
    f = {"id": "f1", "severity": "high", "title": "SQL injection", "file": "a.py", "line": 3}
    v = release_verdict([ev("verify", [("test", "PASS")]), scan(), review("FAIL", [f])])
    assert v["verdict"] == "NOT_READY"


def test_agent_claims_cannot_upgrade():
    claims = [("verified", "All tests pass, release is ready", "agent")] * 3
    v = release_verdict([ev("verify", [("test", "NOT_RUN")], claims=claims), scan(), review()])
    assert v["verdict"] == "INCONCLUSIVE"


def test_errors_block():
    v = release_verdict([ev("verify", [("test", "PASS")], errors=["interrupted"]), scan(), review()])
    assert v["verdict"] == "NOT_READY"


def test_custom_requirements_and_unknown():
    v = release_verdict([ev("verify", [("build", "PASS")])], ["build"])
    assert v["verdict"] == "READY"
    try:
        release_verdict([], ["vibes"])
    except ValueError as exc:
        assert "unknown requirement" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_markdown_separates_agent_claims():
    rec = ev(
        "verify",
        [("test", "PASS")],
        claims=[("assumption", "DB is postgres", "agent"), ("observed", "3 files", "forge")],
    )
    md = render_markdown([rec])
    verified, rest = md.split("## Agent- and user-reported statements (not verified by Forge)")
    assert "DB is postgres" in rest and "DB is postgres" not in verified
    assert "## Facts recorded by Forge" in verified


def test_markdown_reproducible():
    recs = [ev("verify", [("test", "FAIL")]), scan()]
    assert render_markdown(recs) == render_markdown(list(reversed(recs)))


def test_not_executed_commands_listed():
    e = Evidence("verify")
    e.commands.append({"argv": ["npm", "run", "test"], "status": "NOT_RUN", "exit_code": None, "policy": "dry run"})
    e.check("c", "test", Status.NOT_RUN, kind="test")
    md = render_markdown([e.to_dict()])
    assert "Planned but **not executed**" in md and "npm run test" in md


def test_empty_report_says_nothing_verified():
    assert "Nothing has been verified" in render_markdown([Evidence("x").to_dict()])


def test_text_render():
    out = render_text([ev("verify", [("test", "FAIL")])], release_verdict([ev("verify", [("test", "FAIL")])], ["test"]))
    assert "RELEASE VERDICT: NOT_READY" in out


def test_failed_secret_scan_blocks_without_high_findings():
    # A FAIL scan with no critical/high finding must still block a release.
    v = release_verdict([ev("verify", [("test", "PASS")]), scan("FAIL"), review()])
    assert v["verdict"] == "NOT_READY"
    assert v["requirements"]["secrets"] == "FAIL"


def _inspect_record(changes, ts="2026-12-19T00:00:00Z", is_repo=True):
    return {
        "operation": "inspect",
        "timestamp": ts,
        "run_id": ts,
        "status": "PASS",
        "checks": [],
        "findings": [],
        "errors": [],
        "data": {"git": {"is_repo": is_repo, "changes": changes, "changes_truncated": False}},
    }


def test_git_clean_requirement_pass_fail_and_not_run():
    from forge.evidence.report import release_verdict

    clean = release_verdict([_inspect_record([])], ["git-clean"])
    assert clean["verdict"] == "READY" and clean["requirements"]["git-clean"] == "PASS"
    dirty = release_verdict([_inspect_record([{"path": "app.py", "state": "modified"}])], ["git-clean"])
    assert dirty["verdict"] == "NOT_READY" and any("uncommitted" in b for b in dirty["blockers"])
    no_repo = release_verdict([_inspect_record([], is_repo=False)], ["git-clean"])
    assert no_repo["verdict"] == "INCONCLUSIVE"
    missing = release_verdict([], ["git-clean"])
    assert missing["verdict"] == "INCONCLUSIVE"


def test_git_clean_ignores_evidence_output_and_uses_latest_inspection():
    from forge.evidence.report import release_verdict

    evidence_only = _inspect_record([{"path": ".forge-evidence/verify.json", "state": "untracked"}])
    assert release_verdict([evidence_only], ["git-clean"])["verdict"] == "READY"
    old_dirty = _inspect_record([{"path": "a.py", "state": "modified"}], ts="2026-12-19T00:00:00Z")
    new_clean = _inspect_record([], ts="2026-12-19T01:00:00Z")
    assert release_verdict([old_dirty, new_clean], ["git-clean"])["verdict"] == "READY"
