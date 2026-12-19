#!/usr/bin/env python3
"""Stdlib secret scanner for agents without the forge CLI.

Usage: python secret_scan.py [PATH]
Prints JSON findings (file, line, type, confidence). Secret values are never
printed. Exit code: 0 no findings, 1 findings, 2 bad path.
Pattern-based: expect false positives and false negatives.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "vendor"}
SKIP_EXT = {".png", ".jpg", ".gif", ".pdf", ".zip", ".gz", ".lock", ".woff", ".woff2", ".ico"}
PATTERNS = {
    "private-key": (re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"), "high"),
    "aws-access-key-id": (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "high"),
    "github-token": (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"), "high"),
    "slack-token": (re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), "high"),
    "stripe-key": (re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}"), "high"),
    "google-api-key": (re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "high"),
    "generic-api-key": (re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}"), "medium"),
    "url-credentials": (re.compile(r"[a-z][a-z0-9+.\-]*://[^\s:/@]+:[^\s@/]{3,}@", re.I), "medium"),
    "assignment": (re.compile(r"(?i)(password|passwd|secret|api[_-]?key|token)[\"']?\s*[:=]\s*[\"']?[^\s\"'$<{]{8,}"), "low"),
}


def main() -> int:
    if any(a in {"-h", "--help"} for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        return 0
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    if not root.exists():
        print(json.dumps({"error": f"path not found: {root}"}))
        return 2
    files = [root] if root.is_file() else []
    if root.is_dir():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            files += [Path(dirpath) / f for f in filenames if Path(f).suffix.lower() not in SKIP_EXT]
    findings = []
    for f in files:
        try:
            data = f.read_bytes()[: 2 * 1024 * 1024]
        except OSError:
            continue
        if b"\0" in data[:8192]:
            continue
        for lineno, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            for name, (rx, conf) in PATTERNS.items():
                if rx.search(line):
                    findings.append({"file": str(f.relative_to(root) if root.is_dir() else f.name), "line": lineno,
                                     "type": name, "confidence": conf})
                    break
    print(json.dumps({"files_scanned": len(files), "findings": findings,
                      "note": "Values withheld. Confirm each finding manually; rotate any real credential."}, indent=2))
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
