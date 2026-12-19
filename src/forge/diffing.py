"""Git diff summarisation (read-only)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.paths import IGNORED_DIRS, read_text_capped
from forge.pathsearch import which as safe_which
from forge.runner import run_command

MAX_ADDED_LINES_PER_FILE = 2000


class DiffError(Exception):
    pass


@dataclass
class FileChange:
    path: str
    status: str = "modified"
    old_path: str | None = None
    additions: int = 0
    deletions: int = 0
    binary: bool = False
    added_lines: list[tuple[int, str]] = field(default_factory=list)
    removed_lines: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "path": self.path,
            "status": self.status,
            "additions": self.additions,
            "deletions": self.deletions,
            "binary": self.binary,
        }
        if self.old_path:
            d["old_path"] = self.old_path
        return d


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _unquote(path: str) -> str:
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1].encode("utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8", "replace")
    return path


def parse_unified_diff(text: str) -> list[FileChange]:
    files: list[FileChange] = []
    cur: FileChange | None = None
    new_line = 0
    for line in text.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r'^diff --git (?:"?a/(.+?)"?) (?:"?b/(.+?)"?)$', line)
            path = _unquote(m.group(2)) if m else line.split(" b/", 1)[-1]
            cur = FileChange(path=path)
            files.append(cur)
            continue
        if cur is None:
            continue
        if line.startswith("new file mode"):
            cur.status = "added"
        elif line.startswith("deleted file mode"):
            cur.status = "deleted"
        elif line.startswith("rename from "):
            cur.status, cur.old_path = "renamed", line[len("rename from ") :]
        elif line.startswith("rename to "):
            cur.path = line[len("rename to ") :]
        elif line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            cur.binary = True
        elif line.startswith("+++ ") or line.startswith("--- "):
            continue
        elif m := _HUNK.match(line):
            new_line = int(m.group(1))
        elif line.startswith("+"):
            cur.additions += 1
            if len(cur.added_lines) < MAX_ADDED_LINES_PER_FILE:
                cur.added_lines.append((new_line, line[1:]))
            new_line += 1
        elif line.startswith("-"):
            cur.deletions += 1
            if len(cur.removed_lines) < MAX_ADDED_LINES_PER_FILE:
                cur.removed_lines.append(line[1:])
        elif line.startswith(" "):
            new_line += 1
    return files


_REF = re.compile(r"[A-Za-z0-9._/@{}\-]+(?:[~^]\d*)*(?:\.\.\.?[A-Za-z0-9._/@{}\-]+(?:[~^]\d*)*)?")


def _validate_ref(ref: str) -> str:
    """Reject refs that could be parsed as options or contain shell/pathspec metacharacters."""
    if not ref or ref.startswith("-") or not _REF.fullmatch(ref):
        raise DiffError(f"invalid git ref: {ref!r}")
    return ref


def collect_diff(
    root: Path, base: str | None = None, staged: bool = False, include_untracked: bool = True
) -> dict[str, Any]:
    if safe_which("git") is None:
        raise DiffError(
            "git is not installed or not on PATH; diff and review need git. Install git, or use 'forgecheck scan secrets' which does not."
        )
    inside = run_command(["git", "rev-parse", "--is-inside-work-tree"], root, timeout=30)
    if inside.exit_code != 0 or inside.stdout.strip() != "true":
        raise DiffError(
            f"{root} is not inside a git repository; diff and review compare your changes with git history. "
            "Run them inside a git work tree (or 'git init' and commit a baseline first). "
            "'forgecheck scan secrets' and 'forgecheck inspect' work without git."
        )
    args = ["git", "-c", "core.quotepath=false", "diff", "--no-color", "--no-ext-diff", "-U0", "--find-renames"]
    if staged:
        args.append("--cached")
    if base:
        args.append(_validate_ref(base))
    elif not staged:
        head = run_command(["git", "rev-parse", "--verify", "-q", "HEAD"], root, timeout=30)
        if head.exit_code == 0:
            args.append("HEAD")
    args.append("--")
    res = run_command(args, root, timeout=120, max_output=32 * 1024 * 1024)
    if res.error or res.blocked:
        raise DiffError(res.error or res.blocked or "git diff failed")
    if res.exit_code != 0:
        raise DiffError(f"git diff failed: {res.stderr.strip()[:300]}")
    if res.stdout_truncated:
        raise DiffError("diff output exceeded 32 MiB; narrow the range")
    files = parse_unified_diff(res.stdout)
    untracked: list[str] = []
    if include_untracked and not staged and not base:
        st = run_command(["git", "ls-files", "--others", "--exclude-standard", "-z"], root, timeout=60)
        if st.exit_code == 0:
            untracked = [
                p
                for p in st.stdout.split("\0")
                if p and not any(part in IGNORED_DIRS or part.endswith(".egg-info") for part in p.split("/")[:-1])
            ]
            for rel in untracked[:500]:
                text, problem = read_text_capped(root / rel, 1024 * 1024)
                fc = FileChange(path=rel, status="untracked", binary=text is None and problem == "binary")
                if text is not None:
                    lines = text.splitlines()
                    fc.additions = len(lines)
                    fc.added_lines = list(enumerate(lines[:MAX_ADDED_LINES_PER_FILE], start=1))
                files.append(fc)
    return {
        "base": base or ("index" if staged else "HEAD"),
        "staged": staged,
        "files": files,
        "totals": {
            "files": len(files),
            "additions": sum(f.additions for f in files),
            "deletions": sum(f.deletions for f in files),
        },
        "untracked_count": len(untracked),
    }
