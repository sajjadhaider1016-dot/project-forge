"""Read-only git inspection. Works without git installed (reports unavailability)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from forge.pathsearch import which as safe_which
from forge.runner import run_command

GIT_TIMEOUT = 30.0


def git_available() -> bool:
    return safe_which("git") is not None


def _git(root: Path, *args: str, max_output: int = 1024 * 1024) -> tuple[int | None, str, str]:
    res = run_command(["git", "-c", "core.quotepath=false", *args], root, timeout=GIT_TIMEOUT, max_output=max_output)
    if res.blocked or res.error:
        return None, "", res.blocked or res.error or ""
    return res.exit_code, res.stdout, res.stderr


def parse_porcelain_z(raw: str) -> list[dict[str, str]]:
    """Parse ``git status --porcelain=v1 -z`` output."""
    entries: list[dict[str, str]] = []
    parts = raw.split("\0")
    i = 0
    while i < len(parts):
        item = parts[i]
        i += 1
        if len(item) < 4:
            continue
        x, y, path = item[0], item[1], item[3:]
        entry = {"path": path, "index": x, "worktree": y}
        if x in "RC" and i < len(parts):
            entry["from"] = parts[i]
            i += 1
        if x == "?" and y == "?":
            entry["state"] = "untracked"
        elif x == "!" and y == "!":
            entry["state"] = "ignored"
        elif "U" in (x, y) or (x, y) in {("A", "A"), ("D", "D")}:
            entry["state"] = "conflicted"
        elif x != " " and y != " ":
            entry["state"] = "staged+modified"
        elif x != " ":
            entry["state"] = "staged"
        else:
            entry["state"] = "modified"
        entries.append(entry)
    return entries


def inspect_git(root: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"available": git_available(), "is_repo": False}
    if not info["available"]:
        info["note"] = "git executable not found on PATH; version-control facts are unknown"
        return info
    code, out, err = _git(root, "rev-parse", "--is-inside-work-tree")
    if code != 0 or out.strip() != "true":
        info["note"] = "not inside a git work tree" if code is not None else f"git failed: {err.strip()[:200]}"
        return info
    info["is_repo"] = True
    _, top, _ = _git(root, "rev-parse", "--show-toplevel")
    top_path = Path(top.strip()) if top.strip() else root
    info["root_is_toplevel"] = top_path.resolve() == root.resolve()
    code, head, _ = _git(root, "rev-parse", "--verify", "-q", "HEAD")
    info["head"] = head.strip() if code == 0 and head.strip() else None
    info["has_commits"] = info["head"] is not None
    code, branch, _ = _git(root, "symbolic-ref", "--short", "-q", "HEAD")
    info["branch"] = branch.strip() if code == 0 and branch.strip() else None
    info["detached"] = info["branch"] is None and info["has_commits"]
    info["root_commit"] = None
    if info["has_commits"]:
        code, roots, _ = _git(root, "rev-list", "--max-parents=0", "HEAD")
        if code == 0 and roots.strip():
            info["root_commit"] = sorted(roots.split())[0]
        code, upstream, _ = _git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
        info["upstream"] = upstream.strip() if code == 0 and upstream.strip() else None
        if info["upstream"]:
            code, counts, _ = _git(root, "rev-list", "--left-right", "--count", "HEAD...@{upstream}")
            if code == 0 and len(counts.split()) == 2:
                ahead, behind = counts.split()
                info["ahead"], info["behind"] = int(ahead), int(behind)
        code, last, _ = _git(root, "log", "-1", "--format=%cI%x00%s")
        if code == 0 and "\0" in last:
            date, subject = last.rstrip("\n").split("\0", 1)
            info["last_commit"] = {"date": date, "subject": subject[:200]}
    code, status, err = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if code == 0:
        changes = parse_porcelain_z(status)
        info["changes"] = changes[:500]
        info["changes_truncated"] = len(changes) > 500
        summary: dict[str, int] = {}
        for c in changes:
            summary[c["state"]] = summary.get(c["state"], 0) + 1
        info["change_summary"] = summary
        info["clean"] = not changes
    else:
        info["changes"] = []
        info["clean"] = None
        info["status_error"] = err.strip()[:300]
    code, remotes, _ = _git(root, "remote")
    info["remotes"] = sorted(set(remotes.split())) if code == 0 else []
    return info
