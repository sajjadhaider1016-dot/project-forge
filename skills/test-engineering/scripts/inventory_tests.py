#!/usr/bin/env python3
"""Inventory test files and skip/focus markers (stdlib only, read-only).

Usage: python inventory_tests.py [PATH]
Prints JSON with counts per naming convention and the locations of skip/only
markers. It does not run tests. Exit code 0, or 2 for a bad path.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "vendor"}
CONVENTIONS = {
    "python test_*.py / *_test.py": re.compile(r"(^|/)(test_[^/]+|[^/]+_test)\.py$"),
    "js/ts *.test.* / *.spec.*": re.compile(r"\.(test|spec)\.(js|jsx|ts|tsx|mjs|cjs)$"),
    "go *_test.go": re.compile(r"_test\.go$"),
    "java/kotlin *Test.*": re.compile(r"Tests?\.(java|kt)$"),
    "ruby *_spec.rb": re.compile(r"_spec\.rb$"),
    "csharp *Tests.cs": re.compile(r"Tests?\.cs$"),
}
MARKERS = re.compile(
    r"@pytest\.mark\.(skip|xfail)\b|@unittest\.skip|\b(it|test|describe)\.(skip|only)\(|\bx(it|describe)\(|\bf(it|describe)\(|"
    r"t\.Skip\(|#\[ignore\]|@Disabled\b|@Ignore\b"
)


def main() -> int:
    if any(a in {"-h", "--help"} for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        return 0
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(json.dumps({"error": f"not a directory: {root}"}))
        return 2
    counts = dict.fromkeys(CONVENTIONS, 0)
    markers = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            rel = (Path(dirpath) / f).relative_to(root).as_posix()
            hit = [name for name, rx in CONVENTIONS.items() if rx.search(rel)]
            for name in hit:
                counts[name] += 1
            if hit:
                try:
                    text = (Path(dirpath) / f).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for i, line in enumerate(text.splitlines(), 1):
                    m = MARKERS.search(line)
                    if m:
                        markers.append({"file": rel, "line": i, "marker": m.group(0)})
    print(json.dumps({"root": root.name, "test_files": {k: v for k, v in counts.items() if v},
                      "skip_or_focus_markers": markers[:200],
                      "note": "Inventory only; no tests were executed."}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
