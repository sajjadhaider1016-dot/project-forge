"""Language and framework detection.

Frameworks are only reported with manifest or configuration evidence. Folder
names alone (e.g. a directory called ``django/``) are never sufficient.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

from forge.paths import read_text_capped, relpath

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".scala": "Scala",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".fs": "F#",
    ".vb": "Visual Basic",
    ".c": "C",
    ".h": "C/C++ header",
    ".cc": "C++",
    ".cpp": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".swift": "Swift",
    ".m": "Objective-C",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".erl": "Erlang",
    ".hs": "Haskell",
    ".lua": "Lua",
    ".r": "R",
    ".jl": "Julia",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".tf": "HCL (Terraform)",
    ".zig": "Zig",
    ".clj": "Clojure",
}

# dependency name -> (framework display name, category)
NPM_FRAMEWORKS: dict[str, tuple[str, str]] = {
    "react": ("React", "ui"),
    "next": ("Next.js", "web"),
    "vue": ("Vue", "ui"),
    "nuxt": ("Nuxt", "web"),
    "svelte": ("Svelte", "ui"),
    "@sveltejs/kit": ("SvelteKit", "web"),
    "@angular/core": ("Angular", "ui"),
    "express": ("Express", "web"),
    "fastify": ("Fastify", "web"),
    "koa": ("Koa", "web"),
    "hono": ("Hono", "web"),
    "@nestjs/core": ("NestJS", "web"),
    "electron": ("Electron", "desktop"),
    "react-native": ("React Native", "mobile"),
    "expo": ("Expo", "mobile"),
    "vite": ("Vite", "build"),
    "webpack": ("webpack", "build"),
    "typescript": ("TypeScript compiler", "build"),
    "jest": ("Jest", "test"),
    "vitest": ("Vitest", "test"),
    "mocha": ("Mocha", "test"),
    "@playwright/test": ("Playwright", "test"),
    "cypress": ("Cypress", "test"),
    "eslint": ("ESLint", "lint"),
    "prisma": ("Prisma", "data"),
    "@prisma/client": ("Prisma", "data"),
    "astro": ("Astro", "web"),
    "@remix-run/node": ("Remix", "web"),
}
PY_FRAMEWORKS: dict[str, tuple[str, str]] = {
    "django": ("Django", "web"),
    "flask": ("Flask", "web"),
    "fastapi": ("FastAPI", "web"),
    "starlette": ("Starlette", "web"),
    "aiohttp": ("aiohttp", "web"),
    "tornado": ("Tornado", "web"),
    "sqlalchemy": ("SQLAlchemy", "data"),
    "pydantic": ("Pydantic", "data"),
    "celery": ("Celery", "jobs"),
    "pytest": ("pytest", "test"),
    "hypothesis": ("Hypothesis", "test"),
    "tox": ("tox", "test"),
    "ruff": ("Ruff", "lint"),
    "mypy": ("mypy", "lint"),
    "black": ("Black", "lint"),
    "streamlit": ("Streamlit", "ui"),
    "pandas": ("pandas", "data"),
    "numpy": ("NumPy", "data"),
    "torch": ("PyTorch", "ml"),
    "click": ("Click", "cli"),
    "typer": ("Typer", "cli"),
}
GO_FRAMEWORKS = {
    "github.com/gin-gonic/gin": "Gin",
    "github.com/labstack/echo": "Echo",
    "github.com/gofiber/fiber": "Fiber",
    "github.com/go-chi/chi": "chi",
}
RUST_FRAMEWORKS = {"actix-web": "Actix Web", "axum": "Axum", "rocket": "Rocket", "tokio": "Tokio", "tauri": "Tauri"}

CONFIG_EVIDENCE: dict[str, tuple[str, str]] = {
    "next.config.js": ("Next.js", "web"),
    "next.config.mjs": ("Next.js", "web"),
    "next.config.ts": ("Next.js", "web"),
    "vite.config.ts": ("Vite", "build"),
    "vite.config.js": ("Vite", "build"),
    "angular.json": ("Angular", "ui"),
    "nuxt.config.ts": ("Nuxt", "web"),
    "svelte.config.js": ("Svelte", "ui"),
    "jest.config.js": ("Jest", "test"),
    "jest.config.ts": ("Jest", "test"),
    "vitest.config.ts": ("Vitest", "test"),
    "playwright.config.ts": ("Playwright", "test"),
    "cypress.config.ts": ("Cypress", "test"),
    "cypress.config.js": ("Cypress", "test"),
    "pytest.ini": ("pytest", "test"),
    "tox.ini": ("tox", "test"),
    "phpunit.xml": ("PHPUnit", "test"),
    "phpunit.xml.dist": ("PHPUnit", "test"),
    "tsconfig.json": ("TypeScript compiler", "build"),
    "CMakeLists.txt": ("CMake", "build"),
    "Package.swift": ("Swift Package Manager", "build"),
    "deno.json": ("Deno", "runtime"),
    "Dockerfile": ("Docker", "infra"),
    "docker-compose.yml": ("Docker Compose", "infra"),
    "compose.yaml": ("Docker Compose", "infra"),
}

_REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._\-]*)")


def _norm_py(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def python_dependencies(root: Path) -> dict[str, str]:
    """Map normalised dependency name -> evidence location."""
    deps: dict[str, str] = {}
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        text, _ = read_text_capped(pyproject)
        try:
            data = tomllib.loads(text or "")
        except tomllib.TOMLDecodeError:
            data = {}
        project = data.get("project", {}) if isinstance(data.get("project"), dict) else {}
        for spec in project.get("dependencies", []) or []:
            m = _REQ_NAME.match(str(spec))
            if m:
                deps.setdefault(_norm_py(m.group(1)), "pyproject.toml: project.dependencies")
        for group, specs in (project.get("optional-dependencies") or {}).items():
            for spec in specs or []:
                m = _REQ_NAME.match(str(spec))
                if m:
                    deps.setdefault(_norm_py(m.group(1)), f"pyproject.toml: project.optional-dependencies.{group}")
        for group, specs in (data.get("dependency-groups") or {}).items():
            for spec in specs or []:
                m = _REQ_NAME.match(str(spec)) if isinstance(spec, str) else None
                if m:
                    deps.setdefault(_norm_py(m.group(1)), f"pyproject.toml: dependency-groups.{group}")
        poetry = data.get("tool", {}).get("poetry", {}) if isinstance(data.get("tool"), dict) else {}
        for section in ("dependencies", "dev-dependencies"):
            for name in poetry.get(section) or {}:
                deps.setdefault(_norm_py(name), f"pyproject.toml: tool.poetry.{section}")
    for req in sorted(root.glob("requirements*.txt")):
        text, _ = read_text_capped(req)
        for line in (text or "").splitlines():
            if line.strip().startswith(("#", "-")):
                continue
            m = _REQ_NAME.match(line)
            if m:
                deps.setdefault(_norm_py(m.group(1)), req.name)
    return deps


def npm_manifest(root: Path) -> tuple[dict[str, Any] | None, str | None]:
    pkg = root / "package.json"
    if not pkg.is_file():
        return None, None
    text, problem = read_text_capped(pkg)
    if text is None:
        return None, f"package.json unreadable: {problem}"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, f"package.json is not valid JSON (line {exc.lineno}): {exc.msg}"
    if not isinstance(data, dict):
        return None, "package.json is not a JSON object"
    return data, None


def detect(root: Path, files: list[Path]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    for f in files:
        lang = LANGUAGE_BY_EXT.get(f.suffix.lower())
        if lang:
            counts[lang] += 1
    languages = [{"name": n, "files": c} for n, c in counts.most_common()]
    frameworks: dict[str, dict[str, Any]] = {}
    warnings: list[str] = []

    def add(name: str, category: str, evidence: str, strength: str) -> None:
        fw = frameworks.setdefault(name, {"name": name, "category": category, "evidence": [], "confidence": strength})
        if evidence not in fw["evidence"]:
            fw["evidence"].append(evidence)
        if strength == "high":
            fw["confidence"] = "high"

    pkg, problem = npm_manifest(root)
    if problem:
        warnings.append(problem)
    if pkg:
        for section in ("dependencies", "devDependencies", "peerDependencies"):
            deps = pkg.get(section) or {}
            if isinstance(deps, dict):
                for dep in deps:
                    if dep in NPM_FRAMEWORKS:
                        name, cat = NPM_FRAMEWORKS[dep]
                        add(name, cat, f"package.json: {section}.{dep}", "high")
    for dep, where in python_dependencies(root).items():
        if dep in PY_FRAMEWORKS:
            name, cat = PY_FRAMEWORKS[dep]
            add(name, cat, f"{where} lists {dep}", "high")
    gomod = root / "go.mod"
    if gomod.is_file():
        text, _ = read_text_capped(gomod)
        for mod, name in GO_FRAMEWORKS.items():
            if text and mod in text:
                add(name, "web", f"go.mod requires {mod}", "high")
    cargo = root / "Cargo.toml"
    if cargo.is_file():
        text, _ = read_text_capped(cargo)
        try:
            data = tomllib.loads(text or "")
        except tomllib.TOMLDecodeError as exc:
            warnings.append(f"Cargo.toml is not valid TOML: {exc}")
            data = {}
        for section in ("dependencies", "dev-dependencies"):
            for dep in data.get(section) or {}:
                if dep in RUST_FRAMEWORKS:
                    add(RUST_FRAMEWORKS[dep], "framework", f"Cargo.toml: {section}.{dep}", "high")
    for build_file in ("pom.xml", "build.gradle", "build.gradle.kts"):
        p = root / build_file
        if p.is_file():
            text, _ = read_text_capped(p)
            if text and "spring-boot" in text:
                add("Spring Boot", "web", f"{build_file} references spring-boot", "high")
    gemfile = root / "Gemfile"
    if gemfile.is_file():
        text, _ = read_text_capped(gemfile)
        if text and re.search(r"""^\s*gem\s+['"]rails['"]""", text, re.M):
            add("Ruby on Rails", "web", "Gemfile: gem 'rails'", "high")
        if text and re.search(r"""^\s*gem\s+['"]rspec""", text, re.M):
            add("RSpec", "test", "Gemfile: gem 'rspec'", "high")
    composer = root / "composer.json"
    if composer.is_file():
        text, _ = read_text_capped(composer)
        try:
            cdata = json.loads(text or "{}")
        except json.JSONDecodeError:
            cdata = {}
            warnings.append("composer.json is not valid JSON")
        req = {**(cdata.get("require") or {}), **(cdata.get("require-dev") or {})} if isinstance(cdata, dict) else {}
        if "symfony/framework-bundle" in req:
            add("Symfony", "web", "composer.json: require.symfony/framework-bundle", "high")
        if "laravel/framework" in req:
            add("Laravel", "web", "composer.json: require.laravel/framework", "high")
        if "phpunit/phpunit" in req:
            add("PHPUnit", "test", "composer.json: require-dev.phpunit/phpunit", "high")
    for f in files:
        if f.parent.resolve() == root.resolve() and f.name in CONFIG_EVIDENCE:
            name, cat = CONFIG_EVIDENCE[f.name]
            add(name, cat, f"config file {relpath(f, root)}", "medium")
    pubspec = root / "pubspec.yaml"
    if pubspec.is_file():
        text, _ = read_text_capped(pubspec)
        if text and re.search(r"^\s+sdk:\s*flutter\s*$", text, re.M):
            add("Flutter", "ui", "pubspec.yaml: dependencies.flutter.sdk = flutter", "high")
    swift_pkg = root / "Package.swift"
    if swift_pkg.is_file():
        text, _ = read_text_capped(swift_pkg)
        if text and "vapor/vapor" in text:
            add("Vapor", "web", "Package.swift depends on vapor/vapor", "high")
    for proj in sorted(root.glob("*.csproj"))[:20]:
        text, _ = read_text_capped(proj)
        if text and 'Sdk="Microsoft.NET.Sdk.Web"' in text:
            add("ASP.NET Core", "web", f"{proj.name}: Sdk=Microsoft.NET.Sdk.Web", "high")
        if text and re.search(r'Include="(xunit|NUnit|MSTest\.TestFramework)"', text, re.I):
            add("xUnit/NUnit/MSTest", "test", f"{proj.name} references a .NET test framework", "high")
    for build_file in ("build.gradle", "build.gradle.kts"):
        p = root / build_file
        if p.is_file():
            text, _ = read_text_capped(p)
            if text and "io.ktor" in text:
                add("Ktor", "web", f"{build_file} references io.ktor", "high")
            if text and "com.android.application" in text:
                add("Android", "mobile", f"{build_file} applies com.android.application", "high")
    if (root / "manage.py").is_file():
        text, _ = read_text_capped(root / "manage.py")
        if text and "django" in text.lower():
            add("Django", "web", "manage.py imports django", "medium")
    return {
        "languages": languages,
        "frameworks": sorted(frameworks.values(), key=lambda f: f["name"]),
        "warnings": warnings,
    }
