"""Repository metadata inventory (read-only)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

from forge.inspect.detect import detect, npm_manifest
from forge.paths import read_text_capped, relpath, walk_files

MANIFESTS = {
    "package.json": "npm",
    "package-lock.json": "npm-lock",
    "pnpm-lock.yaml": "pnpm-lock",
    "yarn.lock": "yarn-lock",
    "bun.lockb": "bun-lock",
    "pyproject.toml": "python",
    "setup.py": "python-setuptools",
    "setup.cfg": "python-setuptools",
    "requirements.txt": "pip",
    "Pipfile": "pipenv",
    "poetry.lock": "poetry-lock",
    "uv.lock": "uv-lock",
    "go.mod": "go",
    "Cargo.toml": "cargo",
    "Cargo.lock": "cargo-lock",
    "pom.xml": "maven",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "Gemfile": "bundler",
    "composer.json": "composer",
    "mix.exs": "mix",
    "pubspec.yaml": "dart",
    "Package.swift": "swiftpm",
    "CMakeLists.txt": "cmake",
    "Makefile": "make",
    "justfile": "just",
    "Taskfile.yml": "task",
    "deno.json": "deno",
}
INSTRUCTION_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    ".github/copilot-instructions.md",
    ".cursorrules",
    "CONTRIBUTING.md",
    "README.md",
    "README.rst",
    "README.txt",
    "README",
    "SECURITY.md",
    "docs/CONTRIBUTING.md",
)
CI_PATTERNS = {
    "github-actions": [".github/workflows/*.yml", ".github/workflows/*.yaml"],
    "gitlab-ci": [".gitlab-ci.yml"],
    "circleci": [".circleci/config.yml"],
    "azure-pipelines": ["azure-pipelines.yml", ".azure-pipelines/*.yml"],
    "jenkins": ["Jenkinsfile"],
    "bitbucket-pipelines": ["bitbucket-pipelines.yml"],
    "travis": [".travis.yml"],
    "buildkite": [".buildkite/pipeline.yml"],
    "drone": [".drone.yml"],
    "woodpecker": [".woodpecker.yml", ".woodpecker/*.yml"],
}
CONTAINER_FILES = (
    "Dockerfile",
    "Containerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "compose.yml",
    "compose.yaml",
    ".dockerignore",
)
ENV_TEMPLATES = (".env.example", ".env.sample", ".env.template", "example.env", ".env.dist")
_ENV_NAME = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def env_var_names(path: Path) -> list[str]:
    """Variable NAMES from a dotenv-style file. Values are never returned."""
    text, _ = read_text_capped(path, 256 * 1024)
    names = []
    for line in (text or "").splitlines():
        m = _ENV_NAME.match(line)
        if m:
            names.append(m.group(1))
    return sorted(set(names))


def entry_points(root: Path) -> list[dict[str, str]]:
    eps: list[dict[str, str]] = []
    pkg, _ = npm_manifest(root)
    if pkg:
        if isinstance(pkg.get("main"), str):
            eps.append({"path": pkg["main"], "reason": "package.json main"})
        bins = pkg.get("bin")
        if isinstance(bins, str):
            eps.append({"path": bins, "reason": "package.json bin"})
        elif isinstance(bins, dict):
            for name, target in bins.items():
                eps.append({"path": str(target), "reason": f"package.json bin.{name}"})
        scripts = pkg.get("scripts") or {}
        if isinstance(scripts, dict):
            for key in ("start", "dev", "serve"):
                if key in scripts:
                    eps.append({"path": f"npm run {key}", "reason": f"package.json scripts.{key}"})
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        text, _ = read_text_capped(pyproject)
        try:
            data = tomllib.loads(text or "")
        except tomllib.TOMLDecodeError:
            data = {}
        scripts = (data.get("project") or {}).get("scripts") or {}
        for name, target in scripts.items():
            eps.append({"path": str(target), "reason": f"pyproject.toml project.scripts.{name}"})
    candidates = {
        "manage.py": "Django-style management script",
        "main.go": "Go main package",
        "cmd": "Go cmd/ directory",
        "src/main.rs": "Rust binary crate",
        "src/lib.rs": "Rust library crate",
        "app.py": "conventional app module",
        "main.py": "conventional main module",
        "wsgi.py": "WSGI entry",
        "asgi.py": "ASGI entry",
        "index.js": "conventional Node entry",
        "server.js": "conventional Node entry",
        "src/index.ts": "conventional TS entry",
    }
    for rel, reason in candidates.items():
        if (root / rel).exists():
            eps.append({"path": rel, "reason": reason + " (by convention; verify)"})
    for main in sorted(root.glob("src/*/__main__.py"))[:10]:
        eps.append({"path": relpath(main, root), "reason": "Python package __main__"})
    return eps


def components(root: Path, files: list[Path]) -> list[dict[str, Any]]:
    """Top-level directories with file counts and dominant extensions (a map, not an interpretation)."""
    comp: dict[str, dict[str, Any]] = {}
    for f in files:
        rel = relpath(f, root)
        top = rel.split("/", 1)[0] if "/" in rel else "."
        c = comp.setdefault(top, {"path": top, "files": 0, "extensions": {}})
        c["files"] += 1
        ext = f.suffix.lower() or "(none)"
        c["extensions"][ext] = c["extensions"].get(ext, 0) + 1
    out = []
    for c in sorted(comp.values(), key=lambda x: (-x["files"], x["path"])):
        top_ext = sorted(c["extensions"].items(), key=lambda kv: -kv[1])[:3]
        out.append({"path": c["path"], "files": c["files"], "top_extensions": [e for e, _ in top_ext]})
    return out[:40]


def inventory(root: Path, max_files: int = 20000) -> dict[str, Any]:
    files, truncated = walk_files(root, max_files=max_files)
    rels = {relpath(f, root): f for f in files}
    manifests = [
        {"path": r, "kind": MANIFESTS[Path(r).name]} for r in rels if Path(r).name in MANIFESTS and r.count("/") <= 2
    ]
    instructions = [r for r in INSTRUCTION_FILES if r in rels]
    instructions += sorted(r for r in rels if r.startswith(".cursor/rules/") or r.startswith(".github/instructions/"))
    ci: dict[str, list[str]] = {}
    for provider, patterns in CI_PATTERNS.items():
        matched = sorted({relpath(p, root) for pat in patterns for p in root.glob(pat) if p.is_file()})
        if matched:
            ci[provider] = matched
    containers = [r for r in rels if Path(r).name in CONTAINER_FILES and r.count("/") <= 2]
    env_files = {}
    for r, p in rels.items():
        if Path(r).name in ENV_TEMPLATES:
            env_files[r] = env_var_names(p)
    real_env = sorted(
        r
        for r in rels
        if Path(r).name == ".env" or re.fullmatch(r"\.env\.(local|production|prod|development|dev)", Path(r).name)
    )
    test_dirs = sorted({r.split("/")[0] for r in rels if re.search(r"(^|/)(tests?|__tests__|spec)(/|$)", r)})
    detection = detect(root, files)
    return {
        "file_count": len(files),
        "inventory_truncated": truncated,
        "manifests": sorted(manifests, key=lambda m: m["path"]),
        "instruction_files": instructions,
        "ci": ci,
        "container_files": sorted(containers),
        "env_templates": env_files,
        "env_files_present": real_env,
        "test_locations": test_dirs,
        "entry_points": entry_points(root),
        "components": components(root, files),
        "languages": detection["languages"],
        "frameworks": detection["frameworks"],
        "warnings": detection["warnings"],
        "_files": files,
    }
