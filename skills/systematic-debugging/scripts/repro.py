#!/usr/bin/env python3
"""Run a command several times to check whether a failure reproduces consistently.

Usage: python repro.py [--runs N] [--timeout S] -- COMMAND [ARGS...]

The command is executed as an argument list (no shell). Output is not stored;
only exit codes, durations and a short fingerprint of the last error line are
reported, so secrets in output are not echoed. Exit code: 0 if every run
behaved the same, 1 if results differed (flaky), 2 on usage error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time


def last_error_line(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if any(k in ln for k in ("Error", "error", "FAIL", "Exception", "assert")):
            return ln
    return lines[-1] if lines else ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--timeout", type=float, default=300)
    ap.add_argument("command", nargs=argparse.REMAINDER)
    args = ap.parse_args()
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not cmd or args.runs < 1:
        ap.print_usage(sys.stderr)
        return 2
    runs = []
    for i in range(args.runs):
        start = time.monotonic()
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout, check=False)
            code, out = res.returncode, res.stdout + res.stderr
        except subprocess.TimeoutExpired:
            code, out = None, "timeout"
        except FileNotFoundError:
            print(json.dumps({"error": f"command not found: {cmd[0]}"}))
            return 2
        err = last_error_line(out)
        runs.append({"run": i + 1, "exit_code": code, "duration_s": round(time.monotonic() - start, 2),
                     "error_fingerprint": hashlib.sha256(err.encode()).hexdigest()[:12] if code else None})
    codes = {r["exit_code"] for r in runs}
    prints = {r["error_fingerprint"] for r in runs if r["error_fingerprint"]}
    consistent = len(codes) == 1 and len(prints) <= 1
    failures = sum(1 for r in runs if r["exit_code"] != 0)
    print(json.dumps({"command": cmd, "runs": runs, "failed": failures, "total": len(runs),
                      "consistent": consistent,
                      "verdict": "deterministic-failure" if failures == len(runs) and consistent
                      else "passes" if failures == 0 else "flaky"}, indent=2))
    return 0 if consistent else 1


if __name__ == "__main__":
    raise SystemExit(main())
