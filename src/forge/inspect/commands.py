"""Discover test/build/lint commands with provenance.

``source`` is one of:
* ``tool-convention`` — Forge constructed the argv from a standard tool
  invocation (e.g. ``go test ./...``). It still runs project code.
* ``repository-script`` — the command's behaviour is defined by a repository
  file (``package.json`` scripts, Makefile targets, wrapper scripts). Running it
  executes whatever the repository says, so it needs ``--allow-repo-scripts``.
"""

from __future__ import annotations

import os
import re
import shutil
import tomllib
from pathlib import Path
from typing import Any

from forge.inspect.detect import npm_manifest, python_dependencies
from forge.paths import read_text_capped

KINDS = ("test", "build", "lint", "typecheck", "format", "audit", "package")
# Kinds run when the user does not choose: the others are opt-in (audit contacts registries).
DEFAULT_KINDS = ("test", "build", "lint", "typecheck")
_NPM_PLACEHOLDER_TEST = re.compile(r"no test specified", re.I)


def _cmd(kind: str, argv: list[str], source: str, evidence: str, note: str = "") -> dict[str, Any]:
    program = argv[0]
    available = shutil.which(program) is not None or (Path(program).is_file() if os.path.isabs(program) else False)
    entry = {
        "id": f"{kind}:{' '.join(argv[:3])}",
        "kind": kind,
        "argv": argv,
        "source": source,
        "evidence": evidence,
        "tool_available": available,
    }
    if note:
        entry["note"] = note
    return entry


def _python(root: Path) -> list[str]:
    override = os.environ.get("FORGE_PYTHON")
    if override:
        return [override]
    for venv in (".venv", "venv"):
        cand = root / venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if cand.is_file():
            return [str(cand)]
    found = shutil.which("python")
    if found and os.name == "nt" and "windowsapps" in found.lower() and shutil.which("py"):
        return ["py", "-3"]  # avoid the Microsoft Store alias stub
    if found:
        return ["python"]
    if shutil.which("python3"):
        return ["python3"]
    return ["py", "-3"] if os.name == "nt" else ["python3"]


def _node_runner(root: Path) -> str:
    if (root / "pnpm-lock.yaml").is_file():
        return "pnpm"
    if (root / "yarn.lock").is_file():
        return "yarn"
    if (root / "bun.lockb").is_file() or (root / "bun.lock").is_file():
        return "bun"
    return "npm"


def _make_targets(path: Path) -> set[str]:
    text, _ = read_text_capped(path, 512 * 1024)
    return set(re.findall(r"^([A-Za-z0-9_.\-]+)\s*:(?!=)", text or "", re.M))


def discover(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    cmds: list[dict[str, Any]] = []
    notes: list[str] = []

    # --- Python
    pyproject = root / "pyproject.toml"
    pydata: dict[str, Any] = {}
    if pyproject.is_file():
        text, _ = read_text_capped(pyproject)
        try:
            pydata = tomllib.loads(text or "")
        except tomllib.TOMLDecodeError as exc:
            notes.append(f"pyproject.toml is not valid TOML: {exc}")
    tool = pydata.get("tool", {}) if isinstance(pydata.get("tool"), dict) else {}
    pydeps = python_dependencies(root)
    has_py_tests = (
        any(root.glob("tests/**/test_*.py")) or any(root.glob("test_*.py")) or any(root.glob("tests/**/*_test.py"))
    )
    pytest_evidence = None
    if "pytest" in tool or "ini_options" in tool.get("pytest", {}):
        pytest_evidence = "pyproject.toml [tool.pytest]"
    elif (root / "pytest.ini").is_file():
        pytest_evidence = "pytest.ini present"
    elif "pytest" in pydeps:
        pytest_evidence = f"{pydeps['pytest']} lists pytest"
    elif (root / "conftest.py").is_file() or any(root.glob("tests/conftest.py")):
        pytest_evidence = "conftest.py present"
    py = _python(root)
    if pytest_evidence:
        cmds.append(_cmd("test", [*py, "-m", "pytest", "-q"], "tool-convention", pytest_evidence))
    elif has_py_tests:
        cmds.append(
            _cmd(
                "test",
                [*py, "-m", "unittest", "discover", "-s", "tests" if (root / "tests").is_dir() else "."],
                "tool-convention",
                "test_*.py files found; no pytest configuration",
                "unittest discovery assumed because no pytest evidence was found",
            )
        )
    if "ruff" in tool or (root / "ruff.toml").is_file() or (root / ".ruff.toml").is_file():
        cmds.append(_cmd("lint", ["ruff", "check", "."], "tool-convention", "ruff configuration present"))
    if "ruff" in tool or (root / "ruff.toml").is_file() or (root / ".ruff.toml").is_file():
        cmds.append(_cmd("format", ["ruff", "format", "--check", "."], "tool-convention", "ruff configuration present"))
    elif "black" in tool:
        cmds.append(_cmd("format", ["black", "--check", "."], "tool-convention", "pyproject.toml [tool.black]"))
    if "pip-audit" in pydeps:
        cmds.append(
            _cmd(
                "audit",
                ["pip-audit"],
                "tool-convention",
                f"{pydeps['pip-audit']} lists pip-audit",
                "audits the active environment and contacts the vulnerability database over the network",
            )
        )
    if "mypy" in tool or (root / "mypy.ini").is_file():
        cmds.append(_cmd("typecheck", ["mypy"], "tool-convention", "mypy configuration present"))
    if pyproject.is_file() or (root / "setup.py").is_file():
        src = "src" if (root / "src").is_dir() else "."
        cmds.append(
            _cmd(
                "build",
                [*py, "-m", "compileall", "-q", src],
                "tool-convention",
                "Python project",
                "byte-compiles sources: a syntax check, not a packaging build",
            )
        )

    # --- Node
    pkg, problem = npm_manifest(root)
    if problem:
        notes.append(problem)
    if pkg:
        runner = _node_runner(root)
        scripts = pkg.get("scripts") or {}
        if not isinstance(scripts, dict):
            scripts = {}
        mapping = {
            "test": "test",
            "build": "build",
            "lint": "lint",
            "typecheck": "typecheck",
            "type-check": "typecheck",
            "tsc": "typecheck",
            "check": "typecheck",
            "format:check": "format",
            "fmt:check": "format",
            "prettier:check": "format",
            "audit": "audit",
        }
        seen_kinds: set[str] = set()
        for script, kind in mapping.items():
            if script in scripts and kind not in seen_kinds:
                body = str(scripts[script])
                if script == "test" and _NPM_PLACEHOLDER_TEST.search(body):
                    notes.append(
                        "package.json scripts.test is the npm placeholder ('no test specified'); not a real test command"
                    )
                    continue
                seen_kinds.add(kind)
                argv = [runner, "run", script] if runner != "yarn" else ["yarn", script]
                cmds.append(_cmd(kind, argv, "repository-script", f"package.json scripts.{script} = {body[:160]!r}"))
        if "typecheck" not in seen_kinds and (root / "tsconfig.json").is_file():
            cmds.append(
                _cmd(
                    "typecheck",
                    ["npx", "--no-install", "tsc", "--noEmit"],
                    "tool-convention",
                    "tsconfig.json present, no typecheck script",
                    "uses the project's installed TypeScript; --no-install stops npx from downloading anything",
                )
            )
        if "audit" not in seen_kinds and (root / "package-lock.json").is_file():
            cmds.append(
                _cmd(
                    "audit",
                    ["npm", "audit", "--audit-level=high"],
                    "tool-convention",
                    "package-lock.json present",
                    "contacts the npm registry; fails on high or critical advisories",
                )
            )
        if pkg.get("private") is not True and pkg.get("name"):
            cmds.append(
                _cmd(
                    "package",
                    [runner if runner in {"npm", "pnpm"} else "npm", "pack", "--dry-run"],
                    "tool-convention",
                    "package.json has a name and is not private",
                    "lists what would be published; writes and publishes nothing",
                )
            )
        if not (root / "node_modules").is_dir():
            notes.append(
                "node_modules/ is absent: Node commands will likely fail until dependencies are installed "
                "(forge never installs them automatically)"
            )

    # --- Go / Rust / JVM / .NET / Ruby / PHP / Make
    if (root / "go.mod").is_file():
        cmds += [
            _cmd("test", ["go", "test", "./..."], "tool-convention", "go.mod"),
            _cmd("build", ["go", "build", "./..."], "tool-convention", "go.mod"),
            _cmd("lint", ["go", "vet", "./..."], "tool-convention", "go.mod"),
        ]
    if (root / "Cargo.toml").is_file():
        cmds += [
            _cmd("test", ["cargo", "test"], "tool-convention", "Cargo.toml"),
            _cmd("build", ["cargo", "build"], "tool-convention", "Cargo.toml"),
            _cmd(
                "lint",
                ["cargo", "clippy", "--all-targets"],
                "tool-convention",
                "Cargo.toml",
                "needs the clippy component (rustup component add clippy)",
            ),
            _cmd("format", ["cargo", "fmt", "--check"], "tool-convention", "Cargo.toml", "needs rustfmt"),
        ]
        cargo_text, _ = read_text_capped(root / "Cargo.toml")
        if re.search(r"^\[package\]", cargo_text or "", re.M):
            cmds.append(
                _cmd(
                    "package",
                    ["cargo", "package", "--list", "--allow-dirty"],
                    "tool-convention",
                    "Cargo.toml [package]",
                    "lists the files that would be packaged; publishes nothing",
                )
            )
    if (root / "pom.xml").is_file():
        if (root / ("mvnw.cmd" if os.name == "nt" else "mvnw")).is_file():
            cmds.append(
                _cmd(
                    "test",
                    [str(root / ("mvnw.cmd" if os.name == "nt" else "mvnw")), "-B", "test"],
                    "repository-script",
                    "Maven wrapper mvnw",
                )
            )
        else:
            cmds.append(_cmd("test", ["mvn", "-B", "test"], "tool-convention", "pom.xml"))
    if (root / "build.gradle").is_file() or (root / "build.gradle.kts").is_file():
        wrapper = root / ("gradlew.bat" if os.name == "nt" else "gradlew")
        if wrapper.is_file():
            cmds.append(_cmd("test", [str(wrapper), "test"], "repository-script", "Gradle wrapper"))
        else:
            cmds.append(_cmd("test", ["gradle", "test"], "tool-convention", "build.gradle"))
    if any(root.glob("*.sln")) or any(root.glob("*.csproj")):
        cmds += [
            _cmd("test", ["dotnet", "test"], "tool-convention", ".sln/.csproj present"),
            _cmd("build", ["dotnet", "build"], "tool-convention", ".sln/.csproj present"),
            _cmd("format", ["dotnet", "format", "--verify-no-changes"], "tool-convention", ".sln/.csproj present"),
        ]
    if (root / "Gemfile").is_file() and (root / "spec").is_dir():
        cmds.append(_cmd("test", ["bundle", "exec", "rspec"], "repository-script", "Gemfile + spec/"))
    elif (root / "Rakefile").is_file() and (root / "test").is_dir():
        cmds.append(_cmd("test", ["bundle", "exec", "rake", "test"], "repository-script", "Rakefile + test/"))
    if (root / "Package.swift").is_file():
        cmds += [
            _cmd("test", ["swift", "test"], "tool-convention", "Package.swift"),
            _cmd("build", ["swift", "build"], "tool-convention", "Package.swift"),
        ]
    pubspec = root / "pubspec.yaml"
    if pubspec.is_file():
        text, _ = read_text_capped(pubspec)
        flutter = bool(re.search(r"^\s+sdk:\s*flutter\s*$", text or "", re.M))
        tool_name = "flutter" if flutter else "dart"
        evidence = "pubspec.yaml depends on the Flutter SDK" if flutter else "pubspec.yaml (Dart package)"
        if (root / "test").is_dir():
            cmds.append(_cmd("test", [tool_name, "test"], "tool-convention", evidence))
        cmds.append(_cmd("lint", [tool_name, "analyze"], "tool-convention", evidence))
    if (root / "CMakeLists.txt").is_file():
        build_dir = root / "build"
        if (build_dir / "CMakeCache.txt").is_file():
            cmds += [
                _cmd("build", ["cmake", "--build", "build"], "tool-convention", "CMakeLists.txt + configured build/"),
                _cmd(
                    "test",
                    ["ctest", "--test-dir", "build", "--output-on-failure"],
                    "tool-convention",
                    "CMakeLists.txt + configured build/",
                    "runs only tests registered with CTest",
                ),
            ]
        else:
            notes.append(
                "CMakeLists.txt found but no configured build/ directory; configure first "
                "(cmake -S . -B build), then forge can run 'cmake --build build' and 'ctest --test-dir build'"
            )
    composer_file = root / "composer.json"
    if composer_file.is_file() and not any(c["kind"] == "test" and "phpunit" in c["argv"][0] for c in cmds):
        text, _ = read_text_capped(composer_file)
        if text and re.search(r'"scripts"\s*:\s*\{[^}]*"test"\s*:', text, re.S):
            cmds.append(_cmd("test", ["composer", "test"], "repository-script", "composer.json scripts.test"))
    if (root / "composer.json").is_file() and (
        (root / "phpunit.xml").is_file() or (root / "phpunit.xml.dist").is_file()
    ):
        cmds.append(_cmd("test", ["vendor/bin/phpunit"], "repository-script", "phpunit.xml"))
    if any(root.glob("*.tf")):
        cmds.append(
            _cmd(
                "lint",
                ["terraform", "fmt", "-check", "-recursive"],
                "tool-convention",
                "*.tf files in the project root",
                "formatting only; 'terraform validate' needs 'terraform init', which downloads providers",
            )
        )
    if (root / "Chart.yaml").is_file():
        cmds.append(_cmd("lint", ["helm", "lint", "."], "tool-convention", "Chart.yaml (Helm chart)"))
    makefile = root / "Makefile"
    if makefile.is_file():
        targets = _make_targets(makefile)
        for kind in DEFAULT_KINDS:
            if kind in targets and not any(c["kind"] == kind for c in cmds):
                cmds.append(_cmd(kind, ["make", kind], "repository-script", f"Makefile target '{kind}'"))
    if not cmds:
        notes.append("no test/build/lint commands could be discovered; verification will be NOT_RUN")
    return cmds, notes
