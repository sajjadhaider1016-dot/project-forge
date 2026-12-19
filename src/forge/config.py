"""Project configuration: ``forge.toml`` or ``[tool.forge]`` in ``pyproject.toml``.

Configuration lives in the repository, so it is untrusted input. It may only
*select among* built-in behaviours; it can never supply a command to run, a path
outside the project, or anything that widens execution. Every setting has a
command-line override, and the effective settings plus their source are recorded
in evidence and reports so a weakened gate is visible to reviewers.

Supported keys::

    [release]
    require = ["test", "lint", "secrets", "review"]   # non-empty, known requirement names
    block_on = "high"                                 # lowest finding severity that blocks: critical|high|medium|low

    [verify]
    checks = ["test", "lint"]                         # subset of test, build, lint, typecheck
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from forge.paths import read_text_capped

VERIFY_KINDS = ("test", "build", "lint", "typecheck", "format", "audit", "package")
SEVERITIES = ("critical", "high", "medium", "low")


class ConfigError(Exception):
    pass


@dataclass
class ForgeConfig:
    source: str | None = None
    require: list[str] | None = None
    block_on: str | None = None
    checks: list[str] | None = None
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "release.require": self.require,
            "release.block_on": self.block_on,
            "verify.checks": self.checks,
        }


def _string_list(value: Any, key: str, allowed: tuple[str, ...]) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{key} must be a non-empty list of strings")
    bad = [v for v in value if v not in allowed]
    if bad:
        raise ConfigError(f"{key}: unknown value(s) {', '.join(bad)}; allowed: {', '.join(allowed)}")
    return list(dict.fromkeys(value))


def _parse(table: dict[str, Any], source: str, known_requirements: tuple[str, ...]) -> ForgeConfig:
    cfg = ForgeConfig(source=source)
    for section in table:
        if section not in ("release", "verify"):
            cfg.warnings.append(f"{source}: unknown section [{section}] ignored")
    release = table.get("release", {})
    verify = table.get("verify", {})
    if not isinstance(release, dict) or not isinstance(verify, dict):
        raise ConfigError(f"{source}: [release] and [verify] must be tables")
    for key in release:
        if key not in ("require", "block_on"):
            cfg.warnings.append(f"{source}: unknown key release.{key} ignored")
    for key in verify:
        if key != "checks":
            cfg.warnings.append(f"{source}: unknown key verify.{key} ignored")
    if "require" in release:
        cfg.require = _string_list(release["require"], f"{source}: release.require", known_requirements)
    if "block_on" in release:
        if release["block_on"] not in SEVERITIES:
            raise ConfigError(f"{source}: release.block_on must be one of {', '.join(SEVERITIES)}")
        cfg.block_on = release["block_on"]
    if "checks" in verify:
        cfg.checks = _string_list(verify["checks"], f"{source}: verify.checks", VERIFY_KINDS)
    return cfg


def load_config(root: Path) -> ForgeConfig:
    """Load configuration from ``root``. Missing configuration yields an empty config."""
    from forge.evidence.report import KNOWN_REQUIREMENTS

    forge_toml = root / "forge.toml"
    pyproject = root / "pyproject.toml"
    if forge_toml.is_file() and not forge_toml.is_symlink():
        text, problem = read_text_capped(forge_toml, 256 * 1024)
        if text is None or problem:
            raise ConfigError(f"forge.toml unreadable: {problem}")
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"forge.toml is not valid TOML: {exc}") from exc
        cfg = _parse(data, "forge.toml", KNOWN_REQUIREMENTS)
        if pyproject.is_file() and "[tool.forge" in (read_text_capped(pyproject)[0] or ""):
            cfg.warnings.append("both forge.toml and [tool.forge] exist; forge.toml wins")
        return cfg
    if pyproject.is_file() and not pyproject.is_symlink():
        text, _ = read_text_capped(pyproject)
        try:
            data = tomllib.loads(text or "")
        except tomllib.TOMLDecodeError:
            return ForgeConfig()  # inspection reports invalid TOML separately
        tool = data.get("tool")
        if isinstance(tool, dict) and isinstance(tool.get("forge"), dict):
            return _parse(tool["forge"], "pyproject.toml [tool.forge]", KNOWN_REQUIREMENTS)
    return ForgeConfig()
