#!/usr/bin/env python3
"""Merge timestamped lines from log files into one sorted timeline (stdlib only, read-only).

Usage: python log_timeline.py [--since ISO] [--until ISO] [--grep REGEX] [--max N] FILE...
Recognises ISO-8601 timestamps (2026-12-19T14:02:11Z, 2026-12-19 14:02:11,123, with or
without an offset). Lines without a timestamp are counted, not shown. Obvious secrets
(key=value credentials, bearer tokens, AWS/GitHub tokens) are masked. Times without an
offset are treated as UTC and reported as such.
Exit codes: 0 ok, 2 usage error or unreadable file.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

TS = re.compile(
    r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:[.,](\d{1,6}))?\s?(Z|[+-]\d{2}:?\d{2})?"
)
MASKS = [
    (re.compile(r"(?i)\b(password|passwd|secret|token|api[_-]?key|authorization)\b(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|\S+)"),
     r"\1\2[REDACTED]"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"), "Bearer [REDACTED]"),
    (re.compile(r"\b(AKIA|ASIA)[A-Z0-9]{16}\b"), "[REDACTED-AWS-KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "[REDACTED-GITHUB-TOKEN]"),
]


def parse_ts(match: re.Match) -> datetime:
    date, time, frac, tz = match.groups()
    frac = (frac or "0").ljust(6, "0")[:6]
    tz = tz or "Z"
    if tz != "Z" and ":" not in tz:
        tz = tz[:3] + ":" + tz[3:]
    iso = f"{date}T{time}.{frac}{'+00:00' if tz == 'Z' else tz}"
    return datetime.fromisoformat(iso).astimezone(UTC)


def parse_bound(value: str | None) -> datetime | None:
    if not value:
        return None
    m = TS.search(value)
    if not m:
        raise SystemExit(f"invalid time: {value!r} (use ISO-8601, e.g. 2026-12-19T14:00:00Z)")
    return parse_ts(m)


def mask(line: str) -> tuple[str, int]:
    count = 0
    for rx, repl in MASKS:
        line, n = rx.subn(repl, line)
        count += n
    return line, count


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--since")
    ap.add_argument("--until")
    ap.add_argument("--grep", help="only lines matching this regex")
    ap.add_argument("--max", type=int, default=500, help="maximum lines to output (default 500)")
    args = ap.parse_args()
    try:
        since, until = parse_bound(args.since), parse_bound(args.until)
        pattern = re.compile(args.grep) if args.grep else None
    except (SystemExit, re.error) as exc:
        print(json.dumps({"error": str(exc)}))
        return 2
    events, untimed, masked = [], 0, 0
    for name in args.files:
        path = Path(name)
        try:
            with path.open(encoding="utf-8", errors="replace") as fh:
                for lineno, line in enumerate(fh, 1):
                    m = TS.search(line)
                    if not m:
                        untimed += 1
                        continue
                    try:
                        when = parse_ts(m)
                    except ValueError:
                        untimed += 1
                        continue
                    if (since and when < since) or (until and when > until):
                        continue
                    if pattern and not pattern.search(line):
                        continue
                    text, n = mask(line.rstrip("\n")[:500])
                    masked += n
                    events.append((when, path.name, lineno, text))
        except OSError as exc:
            print(json.dumps({"error": f"cannot read {name}: {exc.strerror}"}))
            return 2
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    shown = events[: args.max]
    print(json.dumps({
        "timezone": "UTC (timestamps without an offset were assumed to be UTC)",
        "events": [{"time": e[0].strftime("%Y-%m-%dT%H:%M:%S.%fZ"), "source": f"{e[1]}:{e[2]}", "line": e[3]}
                   for e in shown],
        "total_matching": len(events),
        "truncated": len(events) > len(shown),
        "lines_without_timestamp": untimed,
        "values_masked": masked,
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
