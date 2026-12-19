"""Normalise test results from JUnit XML, TAP and common runner summaries.

Parsing never invents results: if counts cannot be read, the status is
INCONCLUSIVE. Zero collected tests is INCONCLUSIVE, never PASS.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from forge.states import Status

MAX_REPORT_BYTES = 50 * 1024 * 1024


class ReportParseError(Exception):
    pass


def _result(
    total: int, passed: int, failed: int, errors: int, skipped: int, source: str, failures: list[str] | None = None
) -> dict[str, Any]:
    if failed or errors:
        status = Status.FAIL
    elif total == 0 or passed == 0:
        status = Status.INCONCLUSIVE
    else:
        status = Status.PASS
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "status": status.value,
        "source": source,
        "failures": (failures or [])[:50],
    }


def parse_junit_xml(text: str, source: str = "junit-xml") -> dict[str, Any]:
    head = text[:4096]
    if re.search(r"<!DOCTYPE|<!ENTITY", text, re.I):
        raise ReportParseError("JUnit XML with DOCTYPE/ENTITY declarations is rejected (entity-expansion risk)")
    if "<testsuite" not in head and "<testsuites" not in head and "<testsuite" not in text[:65536]:
        raise ReportParseError("not a JUnit XML report (no <testsuite> element)")
    try:
        root = ET.fromstring(text)  # noqa: S314 - DOCTYPE/ENTITY rejected above
    except ET.ParseError as exc:
        raise ReportParseError(f"malformed XML: {exc}") from exc
    cases = list(root.iter("testcase"))
    failed = errors = skipped = 0
    failures: list[str] = []
    for case in cases:
        name = f"{case.get('classname', '')}::{case.get('name', '')}".strip(":")
        if case.find("failure") is not None:
            failed += 1
            failures.append(name)
        elif case.find("error") is not None:
            errors += 1
            failures.append(name)
        elif case.find("skipped") is not None:
            skipped += 1
    total = len(cases)
    if total == 0:
        # Fall back to suite attributes when testcases are absent.
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        for s in suites:
            try:
                total += int(s.get("tests", 0))
                failed += int(s.get("failures", 0))
                errors += int(s.get("errors", 0))
                skipped += int(s.get("skipped", s.get("disabled", 0)))
            except ValueError as exc:
                raise ReportParseError(f"non-numeric testsuite attribute: {exc}") from exc
    passed = max(total - failed - errors - skipped, 0)
    return _result(total, passed, failed, errors, skipped, source, failures)


def parse_tap(text: str) -> dict[str, Any]:
    passed = failed = skipped = 0
    failures: list[str] = []
    seen = False
    for line in text.splitlines():
        m = re.match(r"^(not ok|ok)\b\s*(\d+)?\s*-?\s*(.*)$", line.strip())
        if not m:
            continue
        seen = True
        desc = m.group(3)
        if re.search(r"#\s*(skip|todo)", desc, re.I):
            skipped += 1
        elif m.group(1) == "ok":
            passed += 1
        else:
            failed += 1
            failures.append(desc[:200])
    if not seen:
        raise ReportParseError("no TAP result lines found")
    return _result(passed + failed + skipped, passed, failed, 0, skipped, "tap", failures)


# The final pytest summary line. With -q it has no "=" decoration ("1 passed in 0.01s"); without -q it
# is framed ("==== 1 passed in 0.01s ===="). Anchored to a whole line so text such as an assertion
# "assert x == 3" followed by the summary is never mistaken for it.
_PYTEST_SUMMARY = re.compile(
    r"^(?:=+ )?(?P<body>(?:\d+ (?:passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?|rerun)(?:, )?)+"
    r"|no tests ran) in [\d.]+s(?: \([^)\n]*\))?(?: =+)?[ \t]*$",
    re.M,
)
_PYTEST_PART = re.compile(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed|deselected|warnings?)")
_JEST_TESTS = re.compile(r"^Tests:\s+(.*)$", re.M)
_UNITTEST = re.compile(r"^Ran (\d+) tests? in [\d.]+s\s*\n\s*\n?(OK|FAILED|NO TESTS RAN)(?: \((.*)\))?", re.M)
_GO_LINE = re.compile(r"^(ok|FAIL|---\s+FAIL|---\s+PASS|---\s+SKIP)\b", re.M)
_CARGO = re.compile(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored")


def _count(pattern: str, text: str) -> int:
    found = re.search(pattern, text)
    return int(found.group(1)) if found else 0


def parse_summary_text(text: str) -> dict[str, Any] | None:
    """Best-effort parse of runner console output. Returns None if nothing recognisable."""
    # Windows runners print CRLF; line-anchored patterns below expect plain LF.
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    pytest_matches = list(_PYTEST_SUMMARY.finditer(text))
    m = pytest_matches[-1] if pytest_matches else None
    if m:
        counts: dict[str, int] = {}
        for n, kind in _PYTEST_PART.findall(m.group("body")):
            key = "errors" if kind.startswith("error") else kind
            counts[key] = counts.get(key, 0) + int(n)
        passed = counts.get("passed", 0) + counts.get("xpassed", 0)
        failed = counts.get("failed", 0)
        errors = counts.get("errors", 0)
        skipped = counts.get("skipped", 0) + counts.get("xfailed", 0)
        fails = re.findall(r"^(?:FAILED|ERROR) (\S+)", text, re.M)
        return _result(passed + failed + errors + skipped, passed, failed, errors, skipped, "pytest-summary", fails)
    jm = list(_JEST_TESTS.finditer(text))
    if jm:
        body = jm[-1].group(1)
        passed, failed, skipped, total = (
            _count(r"(\d+) passed", body),
            _count(r"(\d+) failed", body),
            _count(r"(\d+) skipped", body) + _count(r"(\d+) todo", body),
            _count(r"(\d+) total", body),
        )
        fails = re.findall(r"^\s*(?:✕|×)\s+(.+?)(?:\s+\(\d+\s*m?s\))?\s*$", text, re.M)
        return _result(total or passed + failed + skipped, passed, failed, 0, skipped, "jest-summary", fails)
    um = list(_UNITTEST.finditer(text))
    if um:
        last = um[-1]
        total = int(last.group(1))
        details = last.group(3) or ""
        failed, errors, skipped = (
            _count(r"failures=(\d+)", details),
            _count(r"errors=(\d+)", details),
            _count(r"skipped=(\d+)", details),
        )
        fails = [
            f"{m.group(2)}.{m.group(1)}"
            if m.group(2) and not m.group(2).endswith(m.group(1))
            else (m.group(2) or m.group(1))
            for m in re.finditer(r"^(?:FAIL|ERROR): (\S+) \(([^)\s]+)\)", text, re.M)
        ]
        return _result(
            total, max(total - failed - errors - skipped, 0), failed, errors, skipped, "unittest-summary", fails
        )
    cm = list(_CARGO.finditer(text))
    if cm:
        p = sum(int(x.group(2)) for x in cm)
        f = sum(int(x.group(3)) for x in cm)
        s = sum(int(x.group(4)) for x in cm)
        fails = re.findall(r"^test (\S+) \.\.\. FAILED", text, re.M)
        return _result(p + f + s, p, f, 0, s, "cargo-summary", fails)
    if _GO_LINE.search(text):
        passed = len(re.findall(r"^--- PASS", text, re.M))
        failed = len(re.findall(r"^--- FAIL", text, re.M))
        skipped = len(re.findall(r"^--- SKIP", text, re.M))
        pkg_fail = len(re.findall(r"^FAIL\s", text, re.M))
        pkg_ok = len(re.findall(r"^ok\s", text, re.M))
        if passed + failed + skipped == 0:
            # go test without -v reports packages only.
            return _result(pkg_ok + pkg_fail, pkg_ok, pkg_fail, 0, 0, "go-test-packages")
        fails = re.findall(r"^\s*--- FAIL: (\S+)", text, re.M)
        return _result(passed + failed + skipped, passed, failed, 0, skipped, "go-test-verbose", fails)
    return None


def collect_file(path: Path) -> dict[str, Any]:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ReportParseError(f"{path}: cannot read ({exc.strerror or exc})") from exc
    if size > MAX_REPORT_BYTES:
        raise ReportParseError(f"{path}: report larger than {MAX_REPORT_BYTES} bytes")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise ReportParseError(f"{path}: cannot read ({exc.strerror or exc})") from exc
    stripped = text.lstrip()
    if stripped.startswith("<"):
        return parse_junit_xml(text)
    if re.search(r"^(?:TAP version|1\.\.\d+|ok \d|not ok \d)", text, re.M):
        return parse_tap(text)
    summary = parse_summary_text(text)
    if summary is None:
        raise ReportParseError(
            f"{path}: unrecognised format (expected JUnit XML, TAP, or pytest/jest/unittest/go/cargo output)"
        )
    return summary


def merge(results: list[dict[str, Any]]) -> dict[str, Any]:
    keys = ("total", "passed", "failed", "errors", "skipped")
    agg = {k: sum(r[k] for r in results) for k in keys}
    failures = [f for r in results for f in r.get("failures", [])]
    return _result(
        agg["total"],
        agg["passed"],
        agg["failed"],
        agg["errors"],
        agg["skipped"],
        "+".join(sorted({r["source"] for r in results})) or "none",
        failures,
    )
