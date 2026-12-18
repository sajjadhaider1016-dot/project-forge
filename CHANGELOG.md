# Changelog

All notable changes are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

Nothing yet.

## [0.1.0] — unreleased (first development version, not published)

### Added
- `forge` CLI (also `project-forge`): `version`, `doctor`, `inspect`, `verify`, `diff`, `review`,
  `scan secrets`, `redact`, `tests collect`, `probe http|dns|tls`, `validate`, `note`, `report`,
  `skills list|validate|export`, `eval list|validate|run|grade`.
- Evidence schema `forge.evidence` 1.0 with five verification states, redaction, atomic writes,
  Markdown/text/JSON reports and a release verdict computed only from recorded evidence.
- Execution policy `forge-default-v1`: dry run by default, argv-only execution, timeouts with
  process-tree kill, output caps, deny lists for destructive, publishing, infrastructure,
  installation and network commands.
- Twelve skills: project-discovery, requirements-engineering, implementation-planning,
  software-development, systematic-debugging, test-engineering, code-review,
  security-engineering, ci-cd-engineering, deployment-engineering, documentation-engineering,
  release-readiness; seven helper scripts.
- Skill validator (spec + strict Forge rules + prompt-injection lint) and exporter for
  Claude Code, Codex, Gemini CLI, Cursor and GitHub Copilot directory layouts.
- Evaluation engine: 17 scenarios, 16 fixture repositories, 32 deterministic checks, transcript
  schema and grader, 6 synthetic example transcripts.
- Test suite (pytest), lint (ruff), type checking (mypy strict), CI workflow for Linux, Windows
  and macOS.
- Documentation set under `docs/`.

### Fixed during development
- Release verdict could be `READY` when the secret scan failed with only medium/low findings.
- Bundled skills and scenarios were not found when installed from a wheel.
- `forge` printed a traceback when its output pipe was closed early.
