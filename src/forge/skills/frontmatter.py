"""Strict parser for the YAML subset used in SKILL.md frontmatter.

Supported: top-level ``key: value`` pairs; plain, single- and double-quoted
scalars; one level of nested mapping (for ``metadata``); block lists of
scalars; literal/folded block scalars (``|``, ``>``, with ``-``/``+``
chomping); full-line and trailing comments.

Anything else (anchors, aliases, tags, flow collections, multi-documents,
tabs used for indentation, duplicate keys) is reported as a problem rather
than guessed at. Values are always returned as strings: the Agent Skills
specification defines all frontmatter values as strings or string maps.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_KEY = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_.\-]*)\s*:(?:\s+(.*)|\s*)$")
_YAML_NON_STRING = re.compile(r"^(?:true|false|yes|no|on|off|null|~|[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?)$", re.I)


@dataclass
class Frontmatter:
    data: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    body_start_line: int = 1
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    present: bool = False


def _strip_comment(value: str) -> str:
    # A '#' preceded by whitespace starts a comment in plain scalars.
    m = re.search(r"\s#", value)
    return value[: m.start()].rstrip() if m else value.rstrip()


def _scalar(raw: str, lineno: int, fm: Frontmatter, key: str) -> str:
    raw = raw.strip()
    if not raw:
        return ""
    if raw[0] in "&*!":
        fm.problems.append(f"line {lineno}: anchors, aliases and tags are not supported ({key})")
        return raw
    if raw[0] in "[{":
        fm.problems.append(f"line {lineno}: flow collections are not supported ({key}); use block style")
        return raw
    if raw[0] == '"':
        m = re.match(r'^"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$', raw)
        if not m:
            fm.problems.append(f"line {lineno}: unterminated or malformed double-quoted string ({key})")
            return raw.strip('"')
        s = m.group(1)
        return s.replace("\\\\", "\0").replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t").replace("\0", "\\")
    if raw[0] == "'":
        m = re.match(r"^'((?:[^']|'')*)'\s*(?:#.*)?$", raw)
        if not m:
            fm.problems.append(f"line {lineno}: unterminated or malformed single-quoted string ({key})")
            return raw.strip("'")
        return m.group(1).replace("''", "'")
    value = _strip_comment(raw)
    if ": " in value:
        fm.problems.append(
            f"line {lineno}: plain value for '{key}' contains ': ' which YAML treats as a mapping; quote it"
        )
    if _YAML_NON_STRING.match(value):
        fm.warnings.append(f"line {lineno}: unquoted '{value}' for '{key}' is parsed by YAML as a non-string; quote it")
    return value


def _block_scalar(indicator: str, lines: list[str], i: int) -> tuple[str, int]:
    style, chomp = indicator[0], indicator[1:2]
    collected: list[str] = []
    indent: int | None = None
    while i < len(lines):
        line = lines[i]
        if line.strip() == "":
            collected.append("")
            i += 1
            continue
        cur = len(line) - len(line.lstrip(" "))
        if cur == 0:
            break
        if indent is None:
            indent = cur
        if cur < indent:
            break
        collected.append(line[indent:])
        i += 1
    while collected and collected[-1] == "" and chomp != "+":
        collected.pop()
    if style == "|":
        text = "\n".join(collected)
    else:
        paras: list[str] = []
        buf: list[str] = []
        for c in collected:
            if c == "":
                paras.append(" ".join(buf))
                buf = []
            else:
                buf.append(c.strip())
        paras.append(" ".join(buf))
        text = "\n".join(p for p in paras)
    if chomp != "-":
        text += "\n"
    return text, i


def parse(text: str) -> Frontmatter:
    fm = Frontmatter()
    if text.startswith("\ufeff"):
        fm.warnings.append("file starts with a UTF-8 BOM; some agents require '---' to be the very first bytes")
        text = text[1:]
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        fm.problems.append("missing YAML frontmatter: the first line must be '---'")
        fm.body = text
        return fm
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].rstrip() in ("---", "..."))
    except StopIteration:
        fm.problems.append("frontmatter is not closed with '---'")
        return fm
    fm.present = True
    block = lines[1:end]
    fm.body = "\n".join(lines[end + 1 :])
    fm.body_start_line = end + 2
    i = 0
    while i < len(block):
        line = block[i]
        lineno = i + 2
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if "\t" in line[: len(line) - len(line.lstrip())]:
            fm.problems.append(f"line {lineno}: tab used for indentation")
            i += 1
            continue
        if line.startswith(" "):
            fm.problems.append(f"line {lineno}: unexpected indentation")
            i += 1
            continue
        m = _KEY.match(line)
        if not m:
            fm.problems.append(f"line {lineno}: expected 'key: value', got {line[:60]!r}")
            i += 1
            continue
        key, raw = m.group(1), (m.group(2) or "")
        if key in fm.data:
            fm.problems.append(f"line {lineno}: duplicate key '{key}'")
        raw_stripped = _strip_comment(raw.strip()) if raw.strip()[:1] not in "\"'" else raw.strip()
        i += 1
        if re.fullmatch(r"[|>][-+]?", raw_stripped):
            value, i = _block_scalar(raw_stripped, block, i)
            fm.data[key] = value
            continue
        if raw_stripped == "":
            # Nested mapping or block list?
            nested: dict[str, str] = {}
            items: list[str] = []
            while i < len(block):
                sub = block[i]
                if not sub.strip() or sub.lstrip().startswith("#"):
                    i += 1
                    continue
                if not sub.startswith(" "):
                    break
                if "\t" in sub[: len(sub) - len(sub.lstrip())]:
                    fm.problems.append(f"line {i + 2}: tab used for indentation")
                    i += 1
                    continue
                content = sub.strip()
                if content.startswith("- ") or content == "-":
                    items.append(_scalar(content[1:], i + 2, fm, key))
                else:
                    sm = _KEY.match(content)
                    if not sm:
                        fm.problems.append(f"line {i + 2}: expected nested 'key: value' under '{key}'")
                    else:
                        if sm.group(2) is None or not sm.group(2).strip():
                            fm.problems.append(
                                f"line {i + 2}: nesting deeper than one level is not supported ({key}.{sm.group(1)})"
                            )
                        if sm.group(1) in nested:
                            fm.problems.append(f"line {i + 2}: duplicate key '{key}.{sm.group(1)}'")
                        nested[sm.group(1)] = _scalar(sm.group(2) or "", i + 2, fm, f"{key}.{sm.group(1)}")
                i += 1
            if nested and items:
                fm.problems.append(f"'{key}' mixes list items and mapping keys")
            fm.data[key] = nested if nested else (items if items else "")
            continue
        fm.data[key] = _scalar(raw, lineno, fm, key)
    return fm
