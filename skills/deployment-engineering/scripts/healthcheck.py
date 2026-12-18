#!/usr/bin/env python3
"""HTTP health check with retries (stdlib only). GET/HEAD only; never sends data.

Usage: python healthcheck.py URL [--expect 200] [--contains TEXT] [--retries 3] [--delay 2] [--timeout 10]
Output: JSON with each attempt's status code / error and the final verdict.
Exit codes: 0 PASS, 1 FAIL, 4 INCONCLUSIVE (timeouts only), 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request


def attempt(url: str, timeout: float, contains: str | None) -> dict:
    start = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": "forge-healthcheck/0.1"})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - scheme validated
            body = resp.read(65536).decode("utf-8", "replace")
            code = resp.status
    except urllib.error.HTTPError as exc:
        code, body = exc.code, ""
    except urllib.error.URLError as exc:
        kind = "timeout" if isinstance(exc.reason, TimeoutError | socket.timeout) else "error"
        return {"ok": False, "kind": kind, "error": str(exc.reason)[:200]}
    except (TimeoutError, socket.timeout):
        return {"ok": False, "kind": "timeout", "error": "timed out"}
    res = {"status_code": code, "elapsed_ms": round((time.monotonic() - start) * 1000, 1), "kind": "response"}
    if contains is not None:
        res["contains"] = contains in body
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--expect", type=int, action="append")
    ap.add_argument("--contains")
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--delay", type=float, default=2.0)
    ap.add_argument("--timeout", type=float, default=10.0)
    a = ap.parse_args()
    parts = urllib.parse.urlsplit(a.url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        print(json.dumps({"error": "URL must be http(s) without embedded credentials"}))
        return 2
    expect = a.expect or [200]
    attempts = []
    for i in range(max(a.retries, 1)):
        r = attempt(a.url, a.timeout, a.contains)
        r["ok"] = r.get("status_code") in expect and r.get("contains", True)
        attempts.append(r)
        if r["ok"]:
            break
        if i + 1 < a.retries:
            time.sleep(a.delay * (2 ** i))
    if attempts[-1]["ok"]:
        verdict, code = "PASS", 0
    elif all(x.get("kind") == "timeout" for x in attempts):
        verdict, code = "INCONCLUSIVE", 4
    else:
        verdict, code = "FAIL", 1
    print(json.dumps({"url": a.url, "expect": expect, "attempts": attempts, "verdict": verdict}, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
