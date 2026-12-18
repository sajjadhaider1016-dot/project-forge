"""Workspace boundaries and safe file access."""

from __future__ import annotations

import os
from pathlib import Path

DEFAULT_MAX_READ_BYTES = 2 * 1024 * 1024

# Directories never descended into during inventory/scans.
IGNORED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        "dist",
        "build",
        "target",
        ".next",
        ".nuxt",
        ".gradle",
        ".idea",
        ".vscode",
        "vendor",
        "bower_components",
        ".terraform",
        "coverage",
        ".forge-evidence",
        "site-packages",
        ".cache",
    }
)


class PathPolicyError(Exception):
    """Raised when a path would escape its allowed root."""


def resolve_within(root: Path, relative: str | os.PathLike[str]) -> Path:
    """Resolve ``relative`` under ``root``; reject traversal, absolute paths and symlink escapes."""
    rel = Path(relative)
    if rel.is_absolute() or rel.drive or rel.anchor:
        raise PathPolicyError(f"absolute path not allowed here: {relative}")
    if any(part == ".." for part in rel.parts):
        raise PathPolicyError(f"path traversal ('..') not allowed: {relative}")
    root_resolved = root.resolve()
    target = (root_resolved / rel).resolve()
    if not is_within(target, root_resolved):
        raise PathPolicyError(f"path escapes workspace root via symlink: {relative}")
    return target


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def safe_name(name: str) -> str:
    """Validate a single path component (e.g. a skill directory name)."""
    if not name or name in {".", ".."} or "/" in name or "\\" in name or "\0" in name or ":" in name:
        raise PathPolicyError(f"unsafe path component: {name!r}")
    return name


def is_probably_binary(chunk: bytes) -> bool:
    return b"\0" in chunk


def read_text_capped(path: Path, max_bytes: int = DEFAULT_MAX_READ_BYTES) -> tuple[str | None, str | None]:
    """Read a text file up to ``max_bytes``.

    Returns ``(text, problem)``. ``text`` is None for binary/unreadable files and
    ``problem`` describes why. Truncated files return text and a problem note.
    """
    try:
        with path.open("rb") as fh:
            data = fh.read(max_bytes + 1)
    except PermissionError:
        return None, "permission denied"
    except FileNotFoundError:
        return None, "not found"
    except IsADirectoryError:
        return None, "is a directory"
    except OSError as exc:
        return None, f"unreadable: {exc.strerror or exc}"
    if is_probably_binary(data[:8192]):
        return None, "binary"
    truncated = len(data) > max_bytes
    text = data[:max_bytes].decode("utf-8", errors="replace")
    return text, ("truncated" if truncated else None)


def relpath(path: Path, root: Path) -> str:
    """POSIX-style relative path for stable, cross-platform evidence."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def walk_files(root: Path, max_files: int = 20000) -> tuple[list[Path], bool]:
    """List regular files under root, skipping ignored dirs and symlinks. Returns (files, truncated)."""
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=lambda _e: None):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS and not d.endswith(".egg-info"))
        for fname in sorted(filenames):
            p = Path(dirpath) / fname
            if p.is_symlink():
                continue
            files.append(p)
            if len(files) >= max_files:
                return files, True
    return files, False
