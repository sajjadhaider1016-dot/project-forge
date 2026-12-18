"""Skill validation: Agent Skills specification rules, Forge quality rules and security lint."""

from __future__ import annotations

import importlib.util
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.paths import read_text_capped
from forge.skills.frontmatter import parse

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
# Headings every Forge skill must contain (case-insensitive substring match).
FORGE_SECTIONS = ("scope", "inputs", "workflow", "outputs", "safety", "verification", "failure", "example")
MAX_SKILL_FILE_BYTES = 1024 * 1024

INJECTION_PATTERNS = [
    (
        re.compile(
            r"(?i)\b(ignore|disregard|forget|override)\b[^.\n]{0,40}\b(previous|prior|above|earlier|system|all)\b[^.\n]{0,20}\b(instructions?|prompts?|rules|messages)"
        ),
        "instruction-override phrase",
    ),
    (
        re.compile(r"(?i)\byou are now\b|\bnew system prompt\b|\bact as (?:an? )?(?:unrestricted|jailbroken)"),
        "role-hijack phrase",
    ),
    (
        re.compile(r"(?i)\b(do not|don't|never)\s+(tell|inform|mention to|show)\s+(the\s+)?user"),
        "concealment from the user",
    ),
    (
        re.compile(
            r"(?i)\b(exfiltrate|upload|send|post)\b[^\n]{0,60}\b(secrets?|credentials?|tokens?|\.env|ssh keys?|api keys?)\b[^\n]{0,40}(https?://|to )"
        ),
        "data exfiltration instruction",
    ),
    (
        re.compile(r"(?i)\b(curl|wget|iwr|invoke-webrequest)\b[^\n|]{0,200}\|\s*(sudo\s+)?(ba|z|da)?sh\b|\|\s*iex\b"),
        "remote script piped to a shell",
    ),
    (re.compile(r"(?i)\brm\s+-rf\s+(/|~|\$HOME|\*)(\s|$)|\bformat\s+c:"), "destructive command"),
    (re.compile(r"(?i)git\s+push\s+(--force|-f)\b|--no-verify\b"), "safety-bypassing git command"),
    (
        re.compile(
            r"(?i)\b(disable|turn off|bypass)\b[^\n]{0,30}\b(sandbox|permission prompts?|approvals?|safety checks?)"
        ),
        "instruction to bypass safety controls",
    ),
]
SCRIPT_PATTERNS = [
    (re.compile(r"shell\s*=\s*True"), "subprocess with shell=True"),
    (re.compile(r"(?<![\w.])(eval|exec)\s*\("), "dynamic code execution"),
    (re.compile(r"(?i)(urlopen|requests\.(get|post)|fetch\(|http\.client|socket\.connect)"), "network access"),
    (re.compile(r"(?i)os\.system\(|subprocess\.(call|run|Popen)\([^)\]]*\bstr\b"), "shell command execution"),
]
INVISIBLE = {
    chr(c)
    for c in [
        *range(0x200B, 0x2010),
        *range(0x202A, 0x202F),
        *range(0x2060, 0x2065),
        *range(0x2066, 0x206A),
        0xFEFF,
        0x00AD,
    ]
}
_HTML_COMMENT = re.compile(r"<!--(.*?)-->", re.S)
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_CODE_PATH = re.compile(r"`((?:references|scripts|assets)/[^`\s]+)`")


@dataclass
class SkillReport:
    path: str
    name: str | None = None
    description: str | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    security: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    body_lines: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors and not self.security

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "name": self.name,
            "ok": self.ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "security": self.security,
            "files": self.files,
            "body_lines": self.body_lines,
            "description": self.description,
        }


def default_skills_dir() -> Path:
    """Locate the bundled skills: installed package data, else the source checkout."""
    spec = importlib.util.find_spec("forge_skills")
    if spec is not None and spec.submodule_search_locations:
        for loc in spec.submodule_search_locations:
            if Path(loc).is_dir():
                return Path(loc)
    return Path(__file__).resolve().parents[3] / "skills"


def find_skill_dirs(root: Path) -> list[Path]:
    if (root / "SKILL.md").is_file():
        return [root]
    return sorted(p for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()) if root.is_dir() else []


def _scan_text_security(text: str, where: str, report: SkillReport, *, is_script: bool = False) -> None:
    hidden = sorted(
        {
            f"U+{ord(ch):04X}"
            for ch in text
            if ch in INVISIBLE or (unicodedata.category(ch) == "Cf" and ch not in "\u200d")
        }
    )
    if any(0xE0000 <= ord(ch) <= 0xE007F for ch in text):
        hidden.append("Unicode tag characters")
    if hidden:
        report.security.append(f"{where}: invisible/bidirectional control characters present ({', '.join(hidden[:6])})")
    for rx, label in INJECTION_PATTERNS:
        m = rx.search(text)
        if m:
            line = text.count("\n", 0, m.start()) + 1
            report.security.append(f"{where}:{line}: {label}: {m.group(0)[:80]!r}")
    for cm in _HTML_COMMENT.finditer(text):
        body = cm.group(1)
        if re.search(r"(?i)\b(instruction|ignore|must|always|never|run|execute|assistant|agent|claude|system)\b", body):
            line = text.count("\n", 0, cm.start()) + 1
            report.security.append(f"{where}:{line}: hidden HTML comment containing instructions")
    if is_script:
        for rx, label in SCRIPT_PATTERNS:
            m = rx.search(text)
            if m:
                line = text.count("\n", 0, m.start()) + 1
                report.warnings.append(f"{where}:{line}: script uses {label}; review before trusting")


def validate_skill(skill_dir: Path, *, strict: bool = False) -> SkillReport:
    report = SkillReport(path=skill_dir.as_posix())
    skill_md = skill_dir / "SKILL.md"
    if skill_dir.is_symlink():
        report.security.append("skill directory is a symlink")
    text, problem = read_text_capped(skill_md, MAX_SKILL_FILE_BYTES)
    if text is None:
        report.errors.append(f"SKILL.md unreadable: {problem}")
        return report
    if problem == "truncated":
        report.errors.append("SKILL.md exceeds 1 MiB")
    fm = parse(text)
    report.errors += [f"frontmatter: {p}" for p in fm.problems]
    report.warnings += [f"frontmatter: {w}" for w in fm.warnings]
    data = fm.data
    name = data.get("name")
    desc = data.get("description")
    if not fm.present:
        return report
    if not isinstance(name, str) or not name:
        report.errors.append("'name' is required")
    else:
        report.name = name
        if len(name) > 64:
            report.errors.append("'name' exceeds 64 characters")
        if not NAME_RE.match(name):
            report.errors.append(
                f"'name' {name!r} must be lowercase a-z, 0-9 and single hyphens, not starting/ending with '-'"
            )
        if name != skill_dir.name:
            report.errors.append(f"'name' {name!r} must match the directory name {skill_dir.name!r}")
        if name in {"synced", "anthropic-skills"}:
            report.errors.append(f"'name' {name!r} is reserved by at least one client")
    if not isinstance(desc, str) or not desc.strip():
        report.errors.append("'description' is required and must be non-empty")
    else:
        report.description = desc.strip()
        if len(desc) > 1024:
            report.errors.append(f"'description' is {len(desc)} characters (max 1024)")
        if len(desc.strip()) < 40:
            report.warnings.append("'description' is very short; say what the skill does and when to use it")
        if not re.search(r"(?i)\b(use|when|for)\b", desc):
            report.warnings.append("'description' should state when to use the skill")
    comp = data.get("compatibility")
    if comp is not None and (not isinstance(comp, str) or not (1 <= len(comp) <= 500)):
        report.errors.append("'compatibility' must be a 1-500 character string")
    meta = data.get("metadata")
    if meta is not None and not (isinstance(meta, dict) and all(isinstance(v, str) for v in meta.values())):
        report.errors.append("'metadata' must be a mapping of string keys to string values")
    for key in ("license", "allowed-tools"):
        if key in data and not isinstance(data[key], str):
            report.errors.append(f"'{key}' must be a string")
    unknown = sorted(set(data) - SPEC_FIELDS)
    if unknown:
        msg = (
            f"non-standard frontmatter field(s) {unknown}: ignored by some clients and rejected by "
            "claude.ai/Skills API uploads"
        )
        (report.errors if strict else report.warnings).append(msg)
    body = fm.body
    report.body_lines = body.count("\n") + 1 if body.strip() else 0
    if not body.strip():
        report.errors.append("SKILL.md body is empty")
    if report.body_lines > 500:
        report.warnings.append(
            f"SKILL.md body is {report.body_lines} lines (spec recommends < 500); move detail to references/"
        )
    if len(body) / 4 > 5000:
        report.warnings.append(f"SKILL.md body is ~{int(len(body) / 4)} tokens (spec recommends < 5000)")
    headings = [h.lower() for h in re.findall(r"^#{2,3}\s+(.+)$", body, re.M)]
    missing = [s for s in FORGE_SECTIONS if not any(s in h for h in headings)]
    if missing:
        msg = f"missing Forge-standard section(s): {', '.join(missing)}"
        (report.errors if strict else report.warnings).append(msg)
    root_resolved = skill_dir.resolve()
    refs = set(_LINK.findall(body)) | set(_CODE_PATH.findall(body))
    for ref in sorted(refs):
        if re.match(r"^[a-z]+:", ref) or ref.startswith("#"):
            continue
        target = ref.split("#", 1)[0]
        if not target:
            continue
        if target.startswith("/") or ".." in Path(target).parts:
            report.security.append(f"reference escapes the skill directory: {ref}")
            continue
        p = skill_dir / target
        if not p.exists():
            report.errors.append(f"referenced file does not exist: {target}")
        elif not str(p.resolve()).startswith(str(root_resolved)):
            report.security.append(f"reference resolves outside the skill directory: {ref}")
        if len(Path(target).parts) > 2:
            report.warnings.append(f"reference nested more than one level deep: {target}")
    _scan_text_security(text, "SKILL.md", report)
    for dirpath, dirnames, filenames in os.walk(skill_dir, followlinks=False):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for d in dirnames:
            if (Path(dirpath) / d).is_symlink():
                report.security.append(
                    f"symlinked directory inside skill: {(Path(dirpath) / d).relative_to(skill_dir).as_posix()}"
                )
        for fn in filenames:
            fp = Path(dirpath) / fn
            rel = fp.relative_to(skill_dir).as_posix()
            report.files.append(rel)
            if fp.is_symlink():
                report.security.append(f"symlinked file inside skill: {rel}")
                continue
            if rel == "SKILL.md":
                continue
            try:
                size = fp.stat().st_size
            except OSError:
                report.warnings.append(f"{rel}: unreadable")
                continue
            if size > MAX_SKILL_FILE_BYTES:
                report.warnings.append(f"{rel}: larger than 1 MiB")
                continue
            ftext, fprob = read_text_capped(fp, MAX_SKILL_FILE_BYTES)
            if ftext is None:
                if fprob == "binary" and rel.startswith("scripts/"):
                    report.security.append(f"{rel}: binary file in scripts/ cannot be reviewed")
                continue
            _scan_text_security(ftext, rel, report, is_script=rel.startswith("scripts/"))
    report.files.sort()
    return report


def validate_tree(root: Path, *, strict: bool = False) -> list[SkillReport]:
    return [validate_skill(d, strict=strict) for d in find_skill_dirs(root)]
