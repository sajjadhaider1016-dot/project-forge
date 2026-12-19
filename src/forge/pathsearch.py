"""Find programs on PATH without ever picking one from the current directory.

``shutil.which`` on Windows searches the current directory before PATH (the cmd.exe rule), and on
every platform it honours relative PATH entries such as ``.`` or an empty entry. Forge is usually
started from inside the repository it inspects, so a repository could ship ``git.exe`` or
``python.bat`` and have Forge run it instead of the real tool, even for read-only commands. This
module searches only absolute PATH entries, in order, and nothing else.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _candidates(name: str) -> list[str]:
    if sys.platform != "win32":
        return [name]
    exts = [e for e in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e]
    if Path(name).suffix.lower() in {e.lower() for e in exts}:
        return [name]
    return [name + e for e in exts]


def _is_executable(path: Path) -> bool:
    if sys.platform == "win32":
        # lexists: Microsoft Store "app execution aliases" (python.exe in WindowsApps) are reparse
        # points that a plain is_file() can report as missing.
        return os.path.lexists(path) and not path.is_dir()
    return path.is_file() and os.access(path, os.X_OK)


def which(name: str, path: str | None = None) -> str | None:
    """Absolute path of ``name`` from absolute PATH entries only, or None.

    A name containing a path separator is not searched for; callers resolve such names against an
    explicit directory themselves.
    """
    if not name or os.sep in name or (os.altsep and os.altsep in name):
        return None
    search = os.environ.get("PATH", "") if path is None else path
    for entry in search.split(os.pathsep):
        entry = entry.strip().strip('"')
        if not entry or not os.path.isabs(entry):
            continue  # "", "." and other relative entries would mean the current directory
        for candidate in _candidates(name):
            full = Path(entry) / candidate
            if _is_executable(full):
                return str(full)
    return None
