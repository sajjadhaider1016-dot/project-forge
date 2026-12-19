"""CI-oriented renderings of evidence: JUnit XML, SARIF 2.1.0 and GitHub Actions annotations.

All three are derived only from evidence records, like the Markdown report. They add
no new judgement: a check's state and a finding's severity are passed through.

Mapping rules (documented in docs/CI-INTEGRATION.md):

* JUnit: one ``testsuite`` per evidence record, one ``testcase`` per check.
  FAIL -> ``failure``, ERROR -> ``error``, NOT_RUN and INCONCLUSIVE -> ``skipped``
  with the state in the message, so an unexecuted check can never show as passed.
  A release verdict, if computed, becomes its own suite.
* SARIF: one result per finding. critical/high -> ``error``, medium -> ``warning``,
  low/info -> ``note``. Checks are not findings and are not emitted.
* GitHub annotations: ``::error``/``::warning``/``::notice`` workflow commands for
  findings and for checks that did not pass. Values are escaped per GitHub's rules,
  so evidence text cannot inject other workflow commands.
"""

from __future__ import annotations

import json
from typing import Any
from xml.etree import ElementTree as ET

from forge import __version__

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
_SARIF_LEVEL = {"critical": "error", "high": "error", "medium": "warning", "low": "note", "info": "note"}
_GH_LEVEL = {"critical": "error", "high": "error", "medium": "warning", "low": "notice", "info": "notice"}
_SECURITY_SEVERITY = {"critical": "9.5", "high": "8.0", "medium": "5.5", "low": "2.0", "info": "0.0"}


def _sorted(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(evidence, key=lambda e: (e["timestamp"], e["run_id"]))


def _xml_safe(text: Any) -> str:
    # XML 1.0 forbids most control characters; drop them rather than emit invalid XML.
    return "".join(ch for ch in str(text) if ch in "\t\n\r" or ord(ch) >= 0x20)


def render_junit(evidence: list[dict[str, Any]], verdict: dict[str, Any] | None = None) -> str:
    suites = ET.Element("testsuites", name="forge")
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for ev in _sorted(evidence):
        suite = ET.SubElement(suites, "testsuite", name=f"forge.{ev['operation']}", timestamp=ev["timestamp"])
        counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
        for chk in ev["checks"]:
            counts["tests"] += 1
            case = ET.SubElement(suite, "testcase", classname=f"forge.{ev['operation']}", name=_xml_safe(chk["title"]))
            detail = _xml_safe(chk.get("detail", ""))
            state = chk["status"]
            if state == "FAIL":
                counts["failures"] += 1
                ET.SubElement(case, "failure", message=detail[:500] or "FAIL", type="FAIL").text = detail
            elif state == "ERROR":
                counts["errors"] += 1
                ET.SubElement(case, "error", message=detail[:500] or "ERROR", type="ERROR").text = detail
            elif state != "PASS":
                counts["skipped"] += 1
                ET.SubElement(case, "skipped", message=f"{state}: {detail}"[:500])
        for k, v in counts.items():
            suite.set(k, str(v))
            totals[k] += v
    if verdict:
        suite = ET.SubElement(suites, "testsuite", name="forge.release")
        case = ET.SubElement(suite, "testcase", classname="forge.release", name="release verdict")
        reasons = "\n".join(verdict["blockers"] + verdict["gaps"])
        counts = {"tests": 1, "failures": 0, "errors": 0, "skipped": 0}
        if verdict["verdict"] == "NOT_READY":
            counts["failures"] = 1
            ET.SubElement(case, "failure", message="NOT_READY", type="NOT_READY").text = _xml_safe(reasons)
        elif verdict["verdict"] == "INCONCLUSIVE":
            counts["skipped"] = 1
            ET.SubElement(case, "skipped", message=_xml_safe(f"INCONCLUSIVE: {reasons}")[:500])
        for k, v in counts.items():
            suite.set(k, str(v))
            totals[k] += v
    for k, v in totals.items():
        suites.set(k, str(v))
    ET.indent(suites)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(suites, encoding="unicode")


def _rule_id(finding: dict[str, Any]) -> str:
    return str(finding.get("rule") or finding.get("category") or finding["id"])


def render_sarif(evidence: list[dict[str, Any]]) -> str:
    rules: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    for ev in _sorted(evidence):
        for f in ev["findings"]:
            rid = _rule_id(f)
            rule = rules.setdefault(
                rid,
                {
                    "id": rid,
                    "shortDescription": {"text": f["title"]},
                    "properties": {"security-severity": _SECURITY_SEVERITY[f["severity"]], "tags": ["forge"]},
                },
            )
            if f.get("category") and f["category"] not in rule["properties"]["tags"]:
                rule["properties"]["tags"].append(f["category"])
            message = f["title"]
            if f.get("remediation"):
                message += f" Remediation: {f['remediation']}"
            result: dict[str, Any] = {
                "ruleId": rid,
                "level": _SARIF_LEVEL[f["severity"]],
                "message": {"text": message},
                "properties": {"forge.operation": ev["operation"], "forge.run_id": ev["run_id"]},
            }
            if f.get("file"):
                region = {"startLine": f["line"]} if f.get("line") else None
                phys: dict[str, Any] = {"artifactLocation": {"uri": str(f["file"]).replace("\\", "/")}}
                if region:
                    phys["region"] = region
                result["locations"] = [{"physicalLocation": phys}]
            results.append(result)
    sarif = {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Project Forge",
                        "version": __version__,
                        "informationUri": "https://github.com/sajjadhaider1016-dot/project-forge",
                        "rules": [rules[k] for k in sorted(rules)],
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2, ensure_ascii=False)


def _gh_escape_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _gh_escape_prop(text: str) -> str:
    return _gh_escape_data(text).replace(":", "%3A").replace(",", "%2C")


def render_github(evidence: list[dict[str, Any]], verdict: dict[str, Any] | None = None) -> str:
    lines: list[str] = []
    for ev in _sorted(evidence):
        for chk in ev["checks"]:
            if chk["status"] == "PASS":
                continue
            level = "error" if chk["status"] in ("FAIL", "ERROR") else "warning"
            title = _gh_escape_prop(f"forge {ev['operation']}: {chk['status']}")
            msg = _gh_escape_data(f"{chk['title']}: {chk.get('detail', '')}".strip(": "))
            lines.append(f"::{level} title={title}::{msg}")
        for f in ev["findings"]:
            title = _gh_escape_prop("forge " + f["severity"] + ": " + f["title"])
            props = [f"title={title}"]
            if f.get("file"):
                path = _gh_escape_prop(str(f["file"]).replace("\\", "/"))
                props.insert(0, f"file={path}")
                if f.get("line"):
                    props.insert(1, f"line={int(f['line'])}")
            body = f["title"] + (f" Remediation: {f['remediation']}" if f.get("remediation") else "")
            lines.append(f"::{_GH_LEVEL[f['severity']]} {','.join(props)}::{_gh_escape_data(body)}")
    if verdict:
        level = {"READY": "notice", "NOT_READY": "error", "INCONCLUSIVE": "warning"}[verdict["verdict"]]
        reasons = "; ".join(verdict["blockers"] + verdict["gaps"]) or "all required evidence is PASS"
        lines.append(f"::{level} title=forge release verdict {verdict['verdict']}::{_gh_escape_data(reasons)}")
    return "\n".join(lines)
