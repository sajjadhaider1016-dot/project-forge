import pytest

from forge.testresults import ReportParseError, collect_file, merge, parse_junit_xml, parse_summary_text, parse_tap

JUNIT = """<?xml version="1.0"?>
<testsuites><testsuite name="s" tests="4">
<testcase classname="a" name="ok1"/><testcase classname="a" name="ok2"/>
<testcase classname="a" name="bad"><failure message="x"/></testcase>
<testcase classname="a" name="sk"><skipped/></testcase>
</testsuite></testsuites>"""


def test_junit_counts():
    r = parse_junit_xml(JUNIT)
    assert (r["total"], r["passed"], r["failed"], r["skipped"], r["status"]) == (4, 2, 1, 1, "FAIL")
    assert r["failures"] == ["a::bad"]


def test_junit_all_skipped_is_inconclusive():
    r = parse_junit_xml('<testsuite tests="1"><testcase name="x"><skipped/></testcase></testsuite>')
    assert r["status"] == "INCONCLUSIVE"


def test_junit_zero_tests_is_inconclusive():
    assert parse_junit_xml('<testsuite tests="0"></testsuite>')["status"] == "INCONCLUSIVE"


@pytest.mark.parametrize(
    "payload",
    [
        '<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;">]><testsuite>&lol2;</testsuite>',
        '<!DOCTYPE x SYSTEM "file:///etc/passwd"><testsuite/>',
    ],
)
def test_junit_entity_attacks_rejected(payload):
    with pytest.raises(ReportParseError, match="DOCTYPE"):
        parse_junit_xml(payload)


def test_junit_malformed():
    with pytest.raises(ReportParseError, match="malformed"):
        parse_junit_xml("<testsuite><testcase></testsuite>")


def test_tap():
    r = parse_tap("TAP version 13\n1..3\nok 1 - a\nnot ok 2 - b\nok 3 - c # SKIP slow\n")
    assert (r["passed"], r["failed"], r["skipped"]) == (1, 1, 1)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("==== 3 passed, 1 skipped in 0.12s ====", ("PASS", 3, 0, 1)),
        ("==== 1 failed, 2 passed in 1.00s ====\nFAILED tests/test_a.py::test_x - assert", ("FAIL", 2, 1, 0)),
        ("==== no tests ran in 0.01s ====", ("INCONCLUSIVE", 0, 0, 0)),
        ("Tests:       1 failed, 4 passed, 5 total", ("FAIL", 4, 1, 0)),
        (
            "----------------------------------------------------------------------\nRan 3 tests in 0.002s\n\nOK",
            ("PASS", 3, 0, 0),
        ),
        ("Ran 3 tests in 0.002s\n\nFAILED (failures=1, skipped=1)", ("FAIL", 1, 1, 1)),
        ("Ran 0 tests in 0.000s\n\nOK", ("INCONCLUSIVE", 0, 0, 0)),
        ("test result: ok. 5 passed; 0 failed; 1 ignored; 0 measured", ("PASS", 5, 0, 1)),
        ("--- PASS: TestA (0.00s)\n--- FAIL: TestB (0.00s)\nFAIL\tpkg\t0.1s", ("FAIL", 1, 1, 0)),
    ],
)
def test_summary_parsers(text, expected):
    r = parse_summary_text(text)
    assert (r["status"], r["passed"], r["failed"], r["skipped"]) == expected


def test_unrecognised_text():
    assert parse_summary_text("hello world") is None


def test_collect_file_formats(tmp_path):
    (tmp_path / "r.xml").write_text(JUNIT, encoding="utf-8")
    (tmp_path / "r.txt").write_text("=== 2 passed in 0.1s ===", encoding="utf-8")
    (tmp_path / "bad.txt").write_text("nothing", encoding="utf-8")
    assert collect_file(tmp_path / "r.xml")["failed"] == 1
    assert collect_file(tmp_path / "r.txt")["status"] == "PASS"
    with pytest.raises(ReportParseError):
        collect_file(tmp_path / "bad.txt")
    with pytest.raises(ReportParseError):
        collect_file(tmp_path / "missing.xml")


def test_merge():
    m = merge([parse_junit_xml(JUNIT), parse_tap("ok 1\nok 2\n")])
    assert m["total"] == 6 and m["status"] == "FAIL"


def test_pytest_summary_with_windows_line_endings():
    from forge.testresults import parse_summary_text

    out = "..F\r\nFAILED tests/test_a.py::test_x - assert 1 == 2\r\n1 failed, 2 passed in 0.05s\r\n"
    r = parse_summary_text(out)
    assert r is not None and r["passed"] == 2 and r["failed"] == 1
    ok = parse_summary_text("..\r\n2 passed in 0.01s\r\n")
    assert ok is not None and ok["passed"] == 2 and ok["failed"] == 0
