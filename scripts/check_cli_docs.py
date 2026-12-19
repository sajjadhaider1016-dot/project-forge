#!/usr/bin/env python3
"""Check that every `forge` command and flag mentioned in the docs exists in the real CLI.

Usage: python scripts/check_cli_docs.py [ROOT]
Scans code blocks and inline code in README.md, CONTRIBUTING.md, docs/, examples/, launch/ and skills/,
plus CI YAML in examples/ and action.yml, for text such as
`forgecheck verify --execute` and asks the installed CLI (`python -m forge <cmd> --help`) whether the
subcommand and each `--flag` exist. Lines containing "planned" or "roadmap" are skipped, so
future ideas can be described. Exit 0 if everything matches, 1 otherwise.
"""

from __future__ import annotations

import re
import subprocess
import sys
from functools import cache
from pathlib import Path

GROUPS = {"skills", "eval", "probe", "scan", "tests", "demo", "bench"}
MENTION = re.compile(r"(?:^|[$(\s])forge(?:check)? ([a-z][a-z-]*)((?: [^|\n]*)?)")
INLINE = re.compile(r"`([^`]+)`")
FLAG = re.compile(r"(?<![\w-])(--[a-z][a-z-]*)")


@cache
def help_text(cmd: tuple[str, ...]) -> str | None:
    r = subprocess.run(
        [sys.executable, "-m", "forge", *cmd, "--help"], capture_output=True, text=True, encoding="utf-8", check=False
    )
    return r.stdout if r.returncode == 0 else None


def files(root: Path) -> list[Path]:
    out = [root / "README.md", root / "CONTRIBUTING.md"]
    for sub in ("docs", "examples", "launch", "skills"):
        out += sorted((root / sub).rglob("*.md")) if (root / sub).is_dir() else []
    out += sorted((root / "examples").rglob("*.yml")) + [root / "action.yml"]
    return [p for p in out if p.is_file()]


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    problems: list[str] = []
    for path in files(root):
        in_fence, lang = False, ""
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                lang = line.strip()[3:].strip().lower()
                continue
            if re.search(r"(?i)planned|roadmap|not implemented", line):
                continue
            # Only code is checked: fenced blocks and `inline code`, never prose.
            # In output blocks (text/console) only "$ forge ..." prompt lines are commands.
            if path.suffix == ".yml":
                snippets = [line] if not line.lstrip().startswith("#") else []
            elif in_fence:
                snippets = [line] if lang not in ("text", "console", "") or line.startswith("$ ") else []
            else:
                snippets = INLINE.findall(line)
            for m in (m for snip in snippets for m in MENTION.finditer(snip)):
                name, rest = m.group(1), m.group(2)
                words = rest.split()
                cmd: tuple[str, ...] = (
                    (name, words[0]) if name in GROUPS and words and not words[0].startswith("-") else (name,)
                )
                text = help_text(cmd)
                where = f"{path.relative_to(root).as_posix()}:{n}"
                if text is None:
                    if help_text((name,)) is None:
                        problems.append(f"{where}: unknown command 'forge {name}'")
                    continue
                # Options after --cmd, --agent-cmd or a bare -- belong to another program.
                scope = re.split(r"\s--(?:agent-)?cmd\b|\s--(?:\s|$)", " " + rest)[0]
                for flag in FLAG.findall(scope):
                    if flag not in text:
                        problems.append(f"{where}: 'forge {' '.join(cmd)}' has no option {flag}")
    for p in sorted(set(problems)):
        print(p)
    print(f"{'FAIL' if problems else 'PASS'}: {len(set(problems))} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
