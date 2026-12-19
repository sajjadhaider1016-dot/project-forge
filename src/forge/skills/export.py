"""Agent adapters: copy validated skills into each agent's documented discovery directory.

Paths come from vendor documentation (see docs/COMPATIBILITY.md, researched
2026-12-18). The exporter never deletes files and never overwrites a modified
skill unless ``force`` is set, in which case the previous copy is moved to a
backup directory outside the skills directory.
"""

from __future__ import annotations

import filecmp
import hashlib
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from forge.paths import PathPolicyError, resolve_within, safe_name
from forge.skills.validate import find_skill_dirs, validate_skill


@dataclass(frozen=True)
class AgentTarget:
    id: str
    display: str
    project_dir: str
    user_dir: str
    also_reads: tuple[str, ...]
    doc: str


AGENTS: dict[str, AgentTarget] = {
    "claude-code": AgentTarget(
        "claude-code", "Claude Code", ".claude/skills", ".claude/skills", (), "https://code.claude.com/docs/en/skills"
    ),
    "codex": AgentTarget(
        "codex", "OpenAI Codex", ".agents/skills", ".agents/skills", (), "https://developers.openai.com/codex/skills"
    ),
    "gemini-cli": AgentTarget(
        "gemini-cli",
        "Gemini CLI",
        ".gemini/skills",
        ".gemini/skills",
        (".agents/skills",),
        "https://geminicli.com/docs/cli/skills/",
    ),
    "cursor": AgentTarget(
        "cursor",
        "Cursor",
        ".cursor/skills",
        ".cursor/skills",
        (".agents/skills", ".claude/skills", ".codex/skills"),
        "https://cursor.com/docs/context/skills",
    ),
    "github-copilot": AgentTarget(
        "github-copilot",
        "GitHub Copilot",
        ".github/skills",
        ".copilot/skills",
        (".claude/skills", ".agents/skills"),
        "https://docs.github.com/en/copilot/concepts/agents/about-agent-skills",
    ),
    "windsurf": AgentTarget(
        "windsurf",
        "Windsurf / Devin Desktop (Cascade)",
        ".windsurf/skills",
        ".codeium/windsurf/skills",
        (".devin/skills", ".agents/skills", ".claude/skills"),
        "https://docs.devin.ai/desktop/cascade/skills",
    ),
    "universal": AgentTarget(
        "universal",
        "Any client reading .agents/skills",
        ".agents/skills",
        ".agents/skills",
        (),
        "https://github.com/vercel-labs/skills/blob/main/docs/agents.md",
    ),
}


class ExportError(Exception):
    pass


def _tree_digest(path: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(f.relative_to(path).as_posix().encode())
        h.update(b"\0")
        h.update(f.read_bytes().replace(b"\r\n", b"\n"))
        h.update(b"\0")
    return h.hexdigest()


def target_dir(agent: str, scope: str, dest: Path | None, home: Path | None = None) -> Path:
    if agent not in AGENTS:
        raise ExportError(f"unknown agent {agent!r}; choose from {', '.join(AGENTS)}")
    t = AGENTS[agent]
    if scope == "user":
        base = home or Path.home()
        return base / t.user_dir
    if scope != "project":
        raise ExportError("scope must be 'project' or 'user'")
    if dest is None:
        raise ExportError("project scope requires a destination project directory")
    if not dest.is_dir():
        raise ExportError(f"destination project directory does not exist: {dest}")
    return dest / t.project_dir


def export_skills(
    source: Path,
    agent: str,
    *,
    scope: str = "project",
    dest: Path | None = None,
    names: list[str] | None = None,
    dry_run: bool = False,
    force: bool = False,
    home: Path | None = None,
) -> dict[str, Any]:
    out_root = target_dir(agent, scope, dest, home)
    base = dest if scope == "project" else (home or Path.home())
    if base is None:  # pragma: no cover - target_dir always gives one of the two
        raise ValueError("no base directory for the export")
    rel_target = out_root.relative_to(base)
    out_root = resolve_within(base, rel_target) if out_root.exists() else out_root
    skills = find_skill_dirs(source)
    if names:
        wanted = set(names)
        skills = [s for s in skills if s.name in wanted]
        missing = wanted - {s.name for s in skills}
        if missing:
            raise ExportError(f"skill(s) not found in {source}: {', '.join(sorted(missing))}")
    if not skills:
        raise ExportError(f"no skills found in {source}")
    results: list[dict[str, Any]] = []
    for skill in skills:
        name = safe_name(skill.name)
        report = validate_skill(skill)
        if not report.ok:
            results.append(
                {
                    "skill": name,
                    "action": "refused",
                    "reason": "validation failed: " + "; ".join((report.errors + report.security)[:3]),
                }
            )
            continue
        for p in skill.rglob("*"):
            if p.is_symlink():
                raise PathPolicyError(f"refusing to export symlink {p}")
        target = out_root / name
        if target.is_symlink():
            results.append({"skill": name, "action": "refused", "reason": "target is a symlink"})
            continue
        if target.exists():
            same = _tree_digest(target) == _tree_digest(skill)
            if same:
                results.append({"skill": name, "action": "unchanged", "path": target.as_posix()})
                continue
            if not force:
                results.append(
                    {
                        "skill": name,
                        "action": "conflict",
                        "path": target.as_posix(),
                        "reason": "existing copy differs (possibly user-modified); rerun with --force to back it up and replace",
                    }
                )
                continue
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            backup = out_root.parent / ".forge-backups" / f"{name}-{stamp}"
            if not dry_run:
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(target), str(backup))
            results.append({"skill": name, "action": "backed-up", "path": backup.as_posix()})
        if dry_run:
            results.append({"skill": name, "action": "would-write", "path": target.as_posix()})
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(skill, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        cmp = filecmp.dircmp(skill, target, ignore=["__pycache__"])
        if cmp.left_only or cmp.diff_files:
            raise ExportError(f"post-copy verification failed for {name}")
        results.append({"skill": name, "action": "written", "path": target.as_posix()})
    t = AGENTS[agent]
    notes = []
    if t.also_reads:
        notes.append(
            f"{t.display} also reads {', '.join(t.also_reads)}; exporting the same skills to several of these "
            "directories can create duplicate entries."
        )
    return {
        "agent": agent,
        "scope": scope,
        "target": out_root.as_posix(),
        "dry_run": dry_run,
        "results": results,
        "notes": notes,
        "doc": t.doc,
    }
