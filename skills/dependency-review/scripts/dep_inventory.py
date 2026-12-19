#!/usr/bin/env python3
"""Read-only dependency and configuration inventory (stdlib only).

Usage: python dep_inventory.py [PATH]
Prints JSON with ecosystems, manifests, lockfiles and risk flags: missing lockfiles,
unbounded/latest ranges, git/URL/path dependencies, install-time scripts and committed
secret-bearing files (names only, never contents). Installs nothing, runs nothing.
Exit codes: 0 no high-severity flags, 1 high-severity flags found, 2 bad path.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

LOCKS = {
    "package.json": ["package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock"],
    "pyproject.toml": ["uv.lock", "poetry.lock", "pdm.lock", "Pipfile.lock", "requirements.txt"],
    "Pipfile": ["Pipfile.lock"],
    "Cargo.toml": ["Cargo.lock"],
    "go.mod": ["go.sum"],
    "Gemfile": ["Gemfile.lock"],
    "composer.json": ["composer.lock"],
    "pubspec.yaml": ["pubspec.lock"],
}
SECRET_FILES = re.compile(r"^(\.env(\..+)?|.*\.(pem|key|p12|pfx)|id_rsa|id_ed25519|credentials(\.json)?|\.npmrc|\.pypirc)$")
SAFE_ENV = {".env.example", ".env.sample", ".env.template"}
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "vendor"}
INSTALL_HOOKS = ("preinstall", "install", "postinstall", "prepare")


def flag(flags, severity, file, message, line=None):
    flags.append({"severity": severity, "file": file, "line": line, "message": message})


def line_of(text: str, needle: str) -> int | None:
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return i
    return None


def npm(root: Path, flags: list) -> dict:
    path = root / "package.json"
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        flag(flags, "medium", "package.json", f"invalid JSON: {exc.msg}")
        return {}
    deps = {}
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, spec in (data.get(section) or {}).items():
            deps[name] = spec
            spec_s = str(spec)
            ln = line_of(text, f'"{name}"')
            if re.match(r"^(git\+|git:|github:|https?:|file:|link:)", spec_s) or ("/" in spec_s and ":" in spec_s):
                flag(flags, "high", "package.json", f"{name} installed from a non-registry source: {spec_s}", ln)
            elif spec_s in ("*", "latest", "") or spec_s.startswith(">="):
                flag(flags, "medium", "package.json", f"{name} has an unbounded range: {spec_s!r}", ln)
    for hook in INSTALL_HOOKS:
        if hook in (data.get("scripts") or {}):
            flag(flags, "medium", "package.json", f"install-time script '{hook}' runs on every install",
                 line_of(text, f'"{hook}"'))
    return deps


def python(root: Path, flags: list) -> dict:
    deps = {}
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        text = pyproject.read_text(encoding="utf-8", errors="replace")
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            flag(flags, "medium", "pyproject.toml", f"invalid TOML: {exc}")
            data = {}
        specs = list((data.get("project") or {}).get("dependencies") or [])
        for group in ((data.get("project") or {}).get("optional-dependencies") or {}).values():
            specs += list(group or [])
        for spec in specs:
            name = re.split(r"[\s<>=!~;\[@]", spec, maxsplit=1)[0]
            deps[name] = spec
            if " @ " in spec and re.search(r"@\s*(git\+|https?:|file:)", spec):
                flag(flags, "high", "pyproject.toml", f"{name} installed from a URL/VCS source", line_of(text, spec))
    for req in sorted(root.glob("requirements*.txt")):
        text = req.read_text(encoding="utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), 1):
            s = line.split("#", 1)[0].strip()
            if not s or s.startswith(("-r", "-c", "--")):
                continue
            if re.match(r"^(git\+|https?:|-e\s)", s) or " @ " in s:
                flag(flags, "high", req.name, f"URL/VCS/editable requirement: {s[:120]}", i)
            elif not re.search(r"==|~=|<", s):
                flag(flags, "low", req.name, f"not pinned: {s[:80]}", i)
            deps[re.split(r"[\s<>=!~;\[@]", s, maxsplit=1)[0]] = s
    if (root / "setup.py").is_file():
        flag(flags, "low", "setup.py", "setup.py executes arbitrary code at build/install time; prefer pyproject.toml")
    return deps


def main() -> int:
    if any(a in {"-h", "--help"} for a in sys.argv[1:]):
        print((__doc__ or "").strip())
        return 0
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(json.dumps({"error": f"not a directory: {root}"}))
        return 2
    flags: list = []
    manifests, lockfiles, ecosystems, deps = [], [], [], {}
    for manifest, locks in LOCKS.items():
        if (root / manifest).is_file():
            manifests.append(manifest)
            present = [lk for lk in locks if (root / lk).is_file()]
            lockfiles += present
            if not present:
                flag(flags, "medium", manifest, f"no lockfile (looked for {', '.join(locks)}); installs may resolve differently")
    if "package.json" in manifests:
        ecosystems.append("npm")
        deps["npm"] = npm(root, flags)
    if "pyproject.toml" in manifests or list(root.glob("requirements*.txt")):
        ecosystems.append("python")
        deps["python"] = python(root, flags)
    for m, eco in (("Cargo.toml", "rust"), ("go.mod", "go"), ("Gemfile", "ruby"), ("composer.json", "php"),
                   ("pubspec.yaml", "dart")):
        if m in manifests:
            ecosystems.append(eco)
    gitignore = (root / ".gitignore").read_text(encoding="utf-8", errors="replace") if (root / ".gitignore").is_file() else ""
    for lk in lockfiles:
        if re.search(rf"^/?{re.escape(lk)}\s*$", gitignore, re.M):
            flag(flags, "medium", ".gitignore", f"lockfile {lk} is ignored, so it is not shared")
    secret_files = []
    for p in root.rglob("*"):
        if any(part in SKIP for part in p.relative_to(root).parts) or not p.is_file():
            continue
        if SECRET_FILES.match(p.name) and p.name not in SAFE_ENV:
            rel = p.relative_to(root).as_posix()
            secret_files.append(rel)
            flag(flags, "high", rel, "file type that usually holds credentials is present in the project; check it is not committed")
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    flags.sort(key=lambda f: (order[f["severity"]], f["file"], f["line"] or 0))
    print(json.dumps({
        "root": str(root),
        "ecosystems": ecosystems,
        "manifests": manifests,
        "lockfiles": lockfiles,
        "dependency_counts": {k: len(v) for k, v in deps.items()},
        "secret_bearing_files": secret_files,
        "flags": flags,
        "not_checked": ["known vulnerabilities (run the ecosystem audit tool)", "transitive dependencies"],
    }, indent=2))
    return 1 if any(f["severity"] in ("critical", "high") for f in flags) else 0


if __name__ == "__main__":
    sys.exit(main())
