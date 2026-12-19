#!/usr/bin/env python3
"""Stdlib-only repository snapshot for agents without the forge CLI.

Usage: python repo_snapshot.py [PATH]
Prints JSON: manifests, instruction files, CI files, env template variable
names (never values), top-level components and git status. Read-only.
Exit codes: 0 ok, 2 bad path.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MANIFESTS = {"package.json", "pyproject.toml", "requirements.txt", "setup.py", "go.mod", "Cargo.toml", "pom.xml",
             "build.gradle", "build.gradle.kts", "Gemfile", "composer.json", "Makefile", "CMakeLists.txt", "deno.json"}
INSTRUCTIONS = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md", "CONTRIBUTING.md", "README.md")
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "vendor", ".next",
        ".mypy_cache", ".ruff_cache", ".pytest_cache", ".tox"}
ENV_TEMPLATES = {".env.example", ".env.sample", ".env.template"}


def git(root: Path, *args: str) -> str | None:
    if not shutil.which("git"):
        return None
    try:
        res = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout if res.returncode == 0 else None


def main() -> int:
    if any(a in {"-h", "--help"} for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        return 0
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(json.dumps({"error": f"not a directory: {root}"}))
        return 2
    manifests, env_names, components = [], {}, {}
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP]
        rel_dir = Path(dirpath).relative_to(root)
        for f in filenames:
            count += 1
            rel = (rel_dir / f).as_posix()
            top = rel.split("/")[0] if "/" in rel else "."
            components[top] = components.get(top, 0) + 1
            if f in MANIFESTS and len(rel_dir.parts) <= 2:
                manifests.append(rel)
            if f in ENV_TEMPLATES:
                text = (Path(dirpath) / f).read_text(encoding="utf-8", errors="replace")
                env_names[rel] = sorted(set(re.findall(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", text, re.M)))
        if count > 20000:
            break
    status = git(root, "status", "--porcelain=v1")
    snapshot = {
        "root": root.name,
        "files_counted": count,
        "manifests": sorted(manifests),
        "instruction_files": [p for p in INSTRUCTIONS if (root / p).is_file()],
        "ci_files": sorted(p.relative_to(root).as_posix() for p in root.glob(".github/workflows/*.y*ml"))
        + [p for p in (".gitlab-ci.yml", "Jenkinsfile", "azure-pipelines.yml", ".circleci/config.yml") if (root / p).is_file()],
        "env_template_names": env_names,
        "components": dict(sorted(components.items(), key=lambda kv: -kv[1])[:30]),
        "git": None if status is None else {
            "branch": (git(root, "rev-parse", "--abbrev-ref", "HEAD") or "").strip() or None,
            "uncommitted": [line[3:] for line in status.splitlines() if line.strip()],
        },
        "note": "Facts only. Frameworks must be confirmed from manifest contents, not folder names.",
    }
    print(json.dumps(snapshot, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
