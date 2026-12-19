#!/usr/bin/env python3
"""Check Markdown docs for broken relative links/anchors and list shell commands in code fences.

Usage: python check_docs.py [PATH] [--commands] [--exclude=SUBDIR ...]
- Verifies relative links ([text](path) and [text](path#anchor)) point to existing files/headings.
- --exclude=SUBDIR skips a directory relative to PATH (repeatable), e.g. test fixtures that are
  broken on purpose.
- With --commands, prints the first word of each command line in ```bash/sh/shell/console/powershell
  fences so they can be checked against the real CLI.
Stdlib only, read-only. Exit code: 0 no broken links, 1 broken links, 2 bad path.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"^```(\w+)?\s*$")
SHELL_LANGS = {"bash", "sh", "shell", "console", "powershell", "pwsh", "ps1", "cmd", "zsh"}


def slug(heading: str) -> str:
    s = heading.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    return {slug(h) for h in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.M)}


def main() -> int:
    if any(a in {"-h", "--help"} for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        return 0
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0] if args else ".").resolve()
    if not root.exists():
        print(json.dumps({"error": f"not found: {root}"}))
        return 2
    excluded = {
        (root / a.split("=", 1)[1]).resolve() for a in sys.argv[1:] if a.startswith("--exclude=") and a[10:]
    }
    docs = [root] if root.is_file() else []
    if root.is_dir():
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [
                d for d in dirnames if d not in SKIP_DIRS and (Path(dirpath) / d).resolve() not in excluded
            ]
            docs += [Path(dirpath) / f for f in filenames if f.lower().endswith((".md", ".markdown"))]
    broken, commands = [], []
    for doc in sorted(docs):
        text = doc.read_text(encoding="utf-8", errors="replace")
        in_fence, lang = False, None
        for lineno, line in enumerate(text.splitlines(), 1):
            fm = FENCE.match(line.strip())
            if fm:
                in_fence, lang = (not in_fence), (fm.group(1) or "").lower()
                continue
            if in_fence:
                if lang in SHELL_LANGS and line.strip() and not line.lstrip().startswith(("#", ">", "...")):
                    cmd = re.sub(r"^\s*(\$|PS>|>)\s*", "", line).strip()
                    if cmd:
                        commands.append({"doc": doc.relative_to(root.parent if root.is_file() else root).as_posix(),
                                         "line": lineno, "program": cmd.split()[0]})
                continue
            for target in LINK.findall(line):
                if re.match(r"^[a-z][a-z0-9+.\-]*:", target, re.I) or target.startswith("#") and not target[1:]:
                    continue
                path_part, _, anchor = target.partition("#")
                dest = doc if not path_part else (doc.parent / path_part)
                rel = doc.relative_to(root).as_posix() if root.is_dir() else doc.name
                if not dest.exists():
                    broken.append({"doc": rel, "line": lineno, "target": target, "problem": "file not found"})
                elif anchor and dest.suffix.lower() in (".md", ".markdown") and slug(anchor) not in anchors(dest):
                    broken.append({"doc": rel, "line": lineno, "target": target, "problem": "anchor not found"})
    out = {"docs_checked": len(docs), "broken_links": broken}
    if "--commands" in sys.argv:
        out["shell_commands"] = commands
        out["programs"] = sorted({c["program"] for c in commands})
    print(json.dumps(out, indent=2))
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
