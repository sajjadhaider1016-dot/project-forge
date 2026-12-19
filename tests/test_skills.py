import os
from pathlib import Path

import pytest

from forge.skills.export import AGENTS, ExportError, export_skills
from forge.skills.frontmatter import parse
from forge.skills.validate import default_skills_dir, find_skill_dirs, validate_skill, validate_tree

EXPECTED_SKILLS = {
    "architecture-decisions",
    "dependency-review",
    "incident-investigation",
    "project-discovery",
    "requirements-engineering",
    "implementation-planning",
    "software-development",
    "systematic-debugging",
    "test-engineering",
    "code-review",
    "security-engineering",
    "ci-cd-engineering",
    "deployment-engineering",
    "documentation-engineering",
    "release-readiness",
}


def make_skill(root: Path, name: str, front: str, body: str = "## Scope\nx\n") -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\n{front}\n---\n\n{body}", encoding="utf-8")
    return d


def test_all_bundled_skills_pass_strict():
    reports = validate_tree(default_skills_dir(), strict=True)
    assert {r.name for r in reports} == EXPECTED_SKILLS
    for r in reports:
        assert r.ok, (r.name, r.errors, r.security)
        assert not r.warnings or all("script uses" in w for w in r.warnings), (r.name, r.warnings)


def test_skills_are_not_templates_of_each_other():
    bodies = {d.name: (d / "SKILL.md").read_text(encoding="utf-8") for d in find_skill_dirs(default_skills_dir())}
    for name, body in bodies.items():
        assert len(body.splitlines()) >= 60, name
        # each skill's workflow section is unique
        wf = body.split("## Workflow", 1)[1].split("## Outputs", 1)[0]
        for other, obody in bodies.items():
            if other != name:
                assert wf not in obody


def test_scripts_exist_and_have_docstrings():
    for script in default_skills_dir().glob("*/scripts/*.py"):
        text = script.read_text(encoding="utf-8")
        assert '"""' in text.split("\n", 3)[1] + text, script
        assert "def main" in text


def test_frontmatter_parsing_features():
    fm = parse(
        '---\nname: a\ndescription: >-\n  folded\n  text\nmetadata:\n  version: "1.0"\n  author: x # c\n'
        "list:\n  - one\n  - 'two'\n---\nbody\n"
    )
    assert fm.data["description"] == "folded text"
    assert fm.data["metadata"] == {"version": "1.0", "author": "x"}
    assert fm.data["list"] == ["one", "two"]
    assert fm.body.strip() == "body" and not fm.problems


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("no frontmatter", "missing YAML frontmatter"),
        ("---\nname: a\n", "not closed"),
        ("---\nname: a\nname: b\n---\n", "duplicate key"),
        ("---\nname: &x a\n---\n", "anchors"),
        ("---\nname: [a, b]\n---\n", "flow collections"),
        ('---\ndescription: "unterminated\n---\n', "double-quoted"),
        ("---\n\tname: a\n---\n", "tab used"),
        ("---\nname: a: b\n---\n", "contains ': '"),
        ("---\nmetadata:\n  a:\n    b: c\n---\n", "deeper than one level"),
    ],
)
def test_frontmatter_problems(text, problem):
    assert any(problem in p for p in parse(text).problems), parse(text).problems


def test_bom_warning():
    assert parse("\ufeff---\nname: a\n---\n").warnings


def test_validator_name_rules(tmp_path):
    for bad in ("Bad-Name", "-lead", "trail-", "double--hyphen", "x" * 65):
        d = make_skill(
            tmp_path / bad.replace("/", "_")[:20],
            bad,
            f"name: {bad}\ndescription: Does a thing. Use when needed for testing.",
        )
        assert not validate_skill(d).ok, bad


def test_validator_name_must_match_dir(tmp_path):
    d = make_skill(tmp_path, "dir-name", "name: other-name\ndescription: Does a thing. Use when needed for testing.")
    assert any("match the directory" in e for e in validate_skill(d).errors)


def test_description_limits(tmp_path):
    d = make_skill(tmp_path, "long", "name: long\ndescription: " + "x" * 1100)
    assert any("max 1024" in e for e in validate_skill(d).errors)


def test_missing_reference(tmp_path):
    d = make_skill(
        tmp_path,
        "refs",
        "name: refs\ndescription: Does a thing. Use when needed for testing.",
        "See [ref](references/missing.md) and `scripts/run.py`.\n",
    )
    errs = validate_skill(d).errors
    assert any("references/missing.md" in e for e in errs) and any("scripts/run.py" in e for e in errs)


def test_unknown_field_strict(tmp_path):
    d = make_skill(
        tmp_path, "extra", "name: extra\ndescription: Does a thing. Use when needed for testing.\nmodel: opus"
    )
    assert validate_skill(d).ok
    assert not validate_skill(d, strict=True).ok


def test_strict_requires_sections(tmp_path):
    d = make_skill(
        tmp_path, "thin", "name: thin\ndescription: Does a thing. Use when needed for testing.", "Just do it.\n"
    )
    assert any("missing Forge-standard section" in e for e in validate_skill(d, strict=True).errors)


@pytest.mark.parametrize("agent", sorted(AGENTS))
def test_export_each_agent(tmp_path, agent):
    proj = tmp_path / "proj"
    proj.mkdir()
    res = export_skills(default_skills_dir(), agent, dest=proj, names=["code-review"])
    assert res["results"][0]["action"] == "written"
    target = proj / AGENTS[agent].project_dir / "code-review" / "SKILL.md"
    assert target.is_file()
    assert validate_skill(target.parent, strict=True).ok


def test_export_conflict_and_force_backup(tmp_path):
    proj = tmp_path / "p"
    proj.mkdir()
    export_skills(default_skills_dir(), "claude-code", dest=proj, names=["code-review"])
    skill_md = proj / ".claude/skills/code-review/SKILL.md"
    skill_md.write_text(skill_md.read_text(encoding="utf-8") + "\nUser edit.\n", encoding="utf-8")
    res = export_skills(default_skills_dir(), "claude-code", dest=proj, names=["code-review"])
    assert res["results"][0]["action"] == "conflict"
    assert "User edit." in skill_md.read_text(encoding="utf-8")
    res = export_skills(default_skills_dir(), "claude-code", dest=proj, names=["code-review"], force=True)
    actions = [r["action"] for r in res["results"]]
    assert actions == ["backed-up", "written"]
    backups = list((proj / ".claude/.forge-backups").iterdir())
    assert len(backups) == 1 and "User edit." in (backups[0] / "SKILL.md").read_text(encoding="utf-8")


def test_export_unchanged_and_dry_run(tmp_path):
    export_skills(default_skills_dir(), "codex", dest=tmp_path, names=["code-review"])
    assert (
        export_skills(default_skills_dir(), "codex", dest=tmp_path, names=["code-review"])["results"][0]["action"]
        == "unchanged"
    )
    res = export_skills(default_skills_dir(), "cursor", dest=tmp_path, dry_run=True)
    assert all(r["action"] == "would-write" for r in res["results"])
    assert not (tmp_path / ".cursor").exists()


def test_export_user_scope_uses_home(tmp_path):
    res = export_skills(default_skills_dir(), "github-copilot", scope="user", home=tmp_path, names=["code-review"])
    assert (tmp_path / ".copilot/skills/code-review/SKILL.md").is_file()
    assert res["notes"]


def test_export_errors(tmp_path):
    with pytest.raises(ExportError):
        export_skills(default_skills_dir(), "not-an-agent", dest=tmp_path)
    with pytest.raises(ExportError):
        export_skills(default_skills_dir(), "codex", dest=tmp_path / "missing")
    with pytest.raises(ExportError):
        export_skills(default_skills_dir(), "codex", dest=tmp_path, names=["nope"])


@pytest.mark.skipif(os.name == "nt", reason="symlink creation needs privileges on Windows")
def test_export_refuses_symlinked_target(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    proj = tmp_path / "proj"
    (proj / ".agents/skills").mkdir(parents=True)
    (proj / ".agents/skills/code-review").symlink_to(outside, target_is_directory=True)
    res = export_skills(default_skills_dir(), "codex", dest=proj, names=["code-review"])
    assert res["results"][0]["action"] == "refused"
    assert not any(outside.iterdir())
