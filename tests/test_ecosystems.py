"""Command discovery and framework detection across ecosystems.

Each case builds a minimal project from real manifest conventions and checks the
argv Forge plans. These tests prove discovery, not that the toolchains are installed.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from forge.inspect.commands import discover
from forge.inspect.detect import detect


def make(root: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return root


def planned(root: Path) -> set[tuple[str, str]]:
    cmds, _ = discover(root)
    return {(c["kind"], " ".join(Path(c["argv"][0]).name.split()[:1] + c["argv"][1:])) for c in cmds}


CASES = {
    "go": (
        {"go.mod": "module x\n"},
        {("test", "go test ./..."), ("build", "go build ./..."), ("lint", "go vet ./...")},
    ),
    "rust": (
        {"Cargo.toml": '[package]\nname="x"\n'},
        {("test", "cargo test"), ("build", "cargo build"), ("lint", "cargo clippy --all-targets")},
    ),
    "swift": ({"Package.swift": "// swift-tools-version:5.9\n"}, {("test", "swift test"), ("build", "swift build")}),
    "dart": (
        {"pubspec.yaml": "name: x\n", "test/a_test.dart": ""},
        {("test", "dart test"), ("lint", "dart analyze")},
    ),
    "flutter": (
        {"pubspec.yaml": "name: x\ndependencies:\n  flutter:\n    sdk: flutter\n", "test/w_test.dart": ""},
        {("test", "flutter test"), ("lint", "flutter analyze")},
    ),
    "dotnet": ({"App.csproj": "<Project/>"}, {("test", "dotnet test"), ("build", "dotnet build")}),
    "maven": ({"pom.xml": "<project/>"}, {("test", "mvn -B test")}),
    "gradle-kotlin": ({"build.gradle.kts": "plugins {}\n"}, {("test", "gradle test")}),
    "ruby-rspec": ({"Gemfile": "", "spec/a_spec.rb": ""}, {("test", "bundle exec rspec")}),
    "ruby-minitest": ({"Gemfile": "", "Rakefile": "", "test/a_test.rb": ""}, {("test", "bundle exec rake test")}),
    "php-phpunit": ({"composer.json": "{}", "phpunit.xml": ""}, {("test", "phpunit")}),
    "php-composer-script": (
        {"composer.json": '{"scripts": {"test": "pest"}}'},
        {("test", "composer test")},
    ),
    "typescript": (
        {"package.json": '{"scripts": {"test": "vitest run"}}', "tsconfig.json": "{}"},
        {("test", "npm run test"), ("typecheck", "npx --no-install tsc --noEmit")},
    ),
    "terraform": ({"main.tf": ""}, {("lint", "terraform fmt -check -recursive")}),
    "helm": ({"Chart.yaml": "name: x\n"}, {("lint", "helm lint .")}),
    "c-make": ({"Makefile": "test:\n\techo ok\nbuild:\n\techo ok\n"}, {("test", "make test"), ("build", "make build")}),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_discovery(tmp_path, name):
    files, expected = CASES[name]
    root = make(tmp_path, files)
    assert planned(root) >= expected


def test_typescript_typecheck_script_wins_over_tsc_fallback(tmp_path):
    root = make(tmp_path, {"package.json": '{"scripts": {"typecheck": "tsc -b"}}', "tsconfig.json": "{}"})
    kinds = [c for c in discover(root)[0] if c["kind"] == "typecheck"]
    assert len(kinds) == 1 and kinds[0]["source"] == "repository-script"


def test_cmake_unconfigured_is_reported_not_guessed(tmp_path):
    root = make(tmp_path, {"CMakeLists.txt": "project(x)\n"})
    cmds, notes = discover(root)
    assert not cmds and any("cmake -S . -B build" in n for n in notes)


def test_cmake_configured(tmp_path):
    root = make(tmp_path, {"CMakeLists.txt": "project(x)\n", "build/CMakeCache.txt": ""})
    assert planned(root) >= {("build", "cmake --build build"), ("test", "ctest --test-dir build --output-on-failure")}


def test_dart_without_tests_plans_no_test_command(tmp_path):
    root = make(tmp_path, {"pubspec.yaml": "name: x\n"})
    assert ("test", "dart test") not in planned(root)


FRAMEWORKS = {
    "Flutter": {"pubspec.yaml": "dependencies:\n  flutter:\n    sdk: flutter\n"},
    "Vapor": {"Package.swift": '.package(url: "https://github.com/vapor/vapor.git", from: "4.0.0")'},
    "ASP.NET Core": {"Web.csproj": '<Project Sdk="Microsoft.NET.Sdk.Web"></Project>'},
    "Ktor": {"build.gradle.kts": 'implementation("io.ktor:ktor-server-core")'},
    "Symfony": {"composer.json": '{"require": {"symfony/framework-bundle": "^7"}}'},
    "CMake": {"CMakeLists.txt": ""},
    "Next.js": {"package.json": '{"dependencies": {"next": "15", "react": "19"}}'},
    "Angular": {"package.json": '{"dependencies": {"@angular/core": "19"}}'},
    "Vue": {"package.json": '{"dependencies": {"vue": "3"}}'},
}


@pytest.mark.parametrize("name", sorted(FRAMEWORKS))
def test_framework_detection_needs_manifest_evidence(tmp_path, name):
    root = make(tmp_path, FRAMEWORKS[name])
    files = [p for p in root.rglob("*") if p.is_file()]
    found = {f["name"]: f for f in detect(root, files)["frameworks"]}
    assert name in found and found[name]["evidence"]


def test_folder_named_like_framework_is_not_evidence(tmp_path):
    root = make(tmp_path, {"flutter/README.md": "", "vapor/x.swift": ""})
    files = [p for p in root.rglob("*") if p.is_file()]
    names = {f["name"] for f in detect(root, files)["frameworks"]}
    assert not names & {"Flutter", "Vapor"}
