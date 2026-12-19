import json
import os

import pytest

from conftest import HAS_GIT, init_repo, needs_git
from forge.inspect.commands import discover
from forge.inspect.detect import detect
from forge.inspect.gitinfo import inspect_git, parse_porcelain_z
from forge.inspect.repo import inventory
from forge.paths import walk_files


def names(frameworks):
    return {f["name"] for f in frameworks}


def test_folder_names_are_not_framework_evidence(fixture_copy):
    root = fixture_copy("folder-name-trap")
    inv = inventory(root)
    assert "Flask" in names(inv["frameworks"])
    assert "Django" not in names(inv["frameworks"]) and "React" not in names(inv["frameworks"])


def test_npm_frameworks_with_evidence(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps({"dependencies": {"react": "19"}, "devDependencies": {"vitest": "3"}})
    )
    d = detect(tmp_path, walk_files(tmp_path)[0])
    fw = {f["name"]: f for f in d["frameworks"]}
    assert fw["React"]["evidence"] == ["package.json: dependencies.react"]
    assert "Vitest" in fw


def test_corrupt_package_json_reported(tmp_path):
    (tmp_path / "package.json").write_text("{ not json", encoding="utf-8")
    inv = inventory(tmp_path)
    assert any("package.json is not valid JSON" in w for w in inv["warnings"])


def test_invalid_toml_reported(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project\nname=", encoding="utf-8")
    _cmds, notes = discover(tmp_path)
    assert any("not valid TOML" in n for n in notes)


def test_env_names_only(fixture_copy):
    root = fixture_copy("missing-env")
    inv = inventory(root)
    assert inv["env_templates"][".env.example"] == ["DATABASE_URL", "LOG_LEVEL", "PAYMENT_API_KEY"]
    assert ".env" in inv["env_files_present"]
    assert "fixture-not-a-real-password" not in json.dumps(inv, default=str)


def test_unicode_and_spaces_in_path(tmp_path):
    root = tmp_path / "projet élève 名前"
    (root / "src dir").mkdir(parents=True)
    (root / "src dir" / "módulo.py").write_text("x = 1\n", encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    inv = inventory(root)
    assert inv["languages"][0]["name"] == "Python"


def test_large_repository_is_capped(tmp_path):
    for i in range(1200):
        (tmp_path / f"f{i}.py").write_text("", encoding="utf-8")
    inv = inventory(tmp_path, max_files=1000)
    assert inv["inventory_truncated"] and inv["file_count"] == 1000


def test_ignored_dirs_skipped(tmp_path):
    (tmp_path / "node_modules" / "react").mkdir(parents=True)
    (tmp_path / "node_modules" / "react" / "index.js").write_text("", encoding="utf-8")
    (tmp_path / "app.py").write_text("", encoding="utf-8")
    files, _ = walk_files(tmp_path)
    assert [f.name for f in files] == ["app.py"]


def test_npm_placeholder_test_not_a_command(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps({"scripts": {"test": 'echo "Error: no test specified" && exit 1'}})
    )
    cmds, notes = discover(tmp_path)
    assert not [c for c in cmds if c["kind"] == "test"]
    assert any("placeholder" in n for n in notes)


def test_command_provenance(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"test": "vitest run", "build": "tsc"}}))
    (tmp_path / "go.mod").write_text("module x\n", encoding="utf-8")
    cmds, _ = discover(tmp_path)
    by = {(c["kind"], c["argv"][0]): c for c in cmds}
    assert by[("test", "npm")]["source"] == "repository-script"
    assert by[("test", "go")]["source"] == "tool-convention"


def test_unittest_fallback(fixture_copy):
    root = fixture_copy("broken-build")
    cmds, _ = discover(root)
    test = next(c for c in cmds if c["kind"] == "test")
    assert test["argv"][-4:] == ["unittest", "discover", "-s", "tests"]


def test_porcelain_parser():
    raw = " M a.py\0?? new file.txt\0R  new.py\0old.py\0UU conflict.py\0A  staged.py\0"
    entries = parse_porcelain_z(raw)
    states = {e["path"]: e["state"] for e in entries}
    assert states == {
        "a.py": "modified",
        "new file.txt": "untracked",
        "new.py": "staged",
        "conflict.py": "conflicted",
        "staged.py": "staged",
    }
    assert next(e for e in entries if e["path"] == "new.py")["from"] == "old.py"


@needs_git
def test_git_dirty_tree(fixture_copy):
    root = init_repo(fixture_copy("wip-changes"))
    (root / "src" / "notes.py").write_text("changed\n", encoding="utf-8")
    (root / "untracked ü.txt").write_text("x", encoding="utf-8")
    g = inspect_git(root)
    assert g["is_repo"] and g["clean"] is False
    assert g["change_summary"] == {"modified": 1, "untracked": 1}
    assert any(c["path"] == "untracked ü.txt" for c in g["changes"])


def test_not_a_repo(tmp_path):
    g = inspect_git(tmp_path)
    assert g["is_repo"] is False


def test_missing_git(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path / "empty-path"))  # git cannot be found
    g = inspect_git(tmp_path)
    assert g["available"] is False and "not found" in g["note"]


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), reason="needs POSIX non-root")
def test_unreadable_manifest(tmp_path):
    p = tmp_path / "package.json"
    p.write_text("{}", encoding="utf-8")
    p.chmod(0)
    try:
        inv = inventory(tmp_path)
        assert any("unreadable" in w for w in inv["warnings"])
    finally:
        p.chmod(0o644)


@pytest.mark.skipif(not HAS_GIT, reason="git not installed")
def test_inspect_cli_json(cli, fixture_copy):
    root = init_repo(fixture_copy("todo-cli"))
    r = cli("inspect", root, "--json")
    assert r.code == 0
    data = r.json()
    assert data["git"]["clean"] is True
    assert any(c["kind"] == "test" for c in data["commands"])
    assert data["project"]["id_source"] == "git-root-commit"


def test_package_managers_infrastructure_and_sensitive_paths(tmp_path):
    from forge.inspect.repo import inventory

    (tmp_path / "package.json").write_text('{"name": "x"}', encoding="utf-8")
    (tmp_path / "pnpm-lock.yaml").write_text("lockfileVersion: 9\n", encoding="utf-8")
    (tmp_path / "poetry.lock").write_text("", encoding="utf-8")
    (tmp_path / "infra").mkdir()
    (tmp_path / "infra" / "main.tf").write_text('resource "x" "y" {}\n', encoding="utf-8")
    (tmp_path / "infra" / "vars.tf").write_text("", encoding="utf-8")
    (tmp_path / "k8s").mkdir()
    (tmp_path / "k8s" / "app.yaml").write_text("apiVersion: apps/v1\nkind: Deployment\n", encoding="utf-8")
    (tmp_path / "k8s" / "notes.yaml").write_text("title: not a manifest\n", encoding="utf-8")
    (tmp_path / "fly.toml").write_text("app = 'x'\n", encoding="utf-8")
    (tmp_path / "src" / "auth").mkdir(parents=True)
    (tmp_path / "src" / "auth" / "login.py").write_text("", encoding="utf-8")
    (tmp_path / "src" / "payments.py").write_text("", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "AUTHORING.md").write_text("", encoding="utf-8")
    (tmp_path / "AUTHORS").write_text("", encoding="utf-8")
    inv = inventory(tmp_path)
    managers = {p["manager"] for p in inv["package_managers"]}
    assert managers == {"pnpm", "poetry"}
    kinds = [i["kind"] for i in inv["infrastructure"]]
    assert kinds.count("terraform") == 1
    assert {"kubernetes manifest", "fly.io"} <= set(kinds)  # set comparison: kinds are labels, not URLs
    assert not any("notes.yaml" in i["evidence"] for i in inv["infrastructure"])
    sensitive = {s["path"] for s in inv["sensitive_paths"]}
    assert {"src/auth/login.py", "src/payments.py"} <= sensitive
    assert "docs/AUTHORING.md" not in sensitive and "AUTHORS" not in sensitive


def test_inspect_text_output_shows_new_sections(cli, tmp_path):
    (tmp_path / "yarn.lock").write_text("", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM python:3.13\n", encoding="utf-8")
    res = cli("inspect", str(tmp_path))
    assert "package managers: yarn" in res.out
    assert "containers/infra: Dockerfile" in res.out
    assert "review carefully" in res.out
