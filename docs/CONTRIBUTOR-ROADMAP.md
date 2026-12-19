# Contributor Roadmap

Concrete contribution opportunities, roughly ordered by impact. Each says where the code lives
and how to know you are done. Pick one, comment on (or open) an issue, and send a pull request.

## Evaluation (highest impact)

| Task | Where | Done when |
|---|---|---|
| Record a real agent transcript for scenarios A–J | `evals/transcripts/` | `forge eval grade --transcript …` runs; provenance `recorded`; agent name, version, model filled in |
| Write a transcript converter for one agent's log format | `src/forge/evals/` | converts a real log to `forge.transcript` 1.0 with tests |
| New scenario for a common failure mode (e.g. flaky test, dependency upgrade) | `evals/fixtures/`, `evals/scenarios/` | `forge eval validate` and `forge eval run` pass |

## CLI and utilities

| Task | Where | Done when |
|---|---|---|
| Test-summary parser for another runner (Vitest, Mocha, PHPUnit, RSpec, dotnet test) with failure names | `src/forge/testresults.py` | parser + tests with real captured output |
| JUnit XML output from `forge verify` | `src/forge/cli.py` | CI systems can display it; schema-valid |
| Command discovery for more ecosystems (Bun, Deno, Poetry scripts, Nx) | `src/forge/inspect/commands.py` | provenance labelled correctly; tests |
| Review rules using Python `ast` instead of regex | `src/forge/review.py` | fewer false positives on the fixtures; tests |
| SARIF import, so findings from tools you already run appear in reports | new module | round-trip test with a real SARIF file |

## Skills

| Task | Where | Done when |
|---|---|---|
| Language-specific references (e.g. Go testing, Rust error handling) for existing skills | `skills/*/references/` | linked from SKILL.md; strict validation passes |
| A new skill that passes the acceptance process | `skills/` | see [SKILL-CONTRIBUTION-GUIDE.md](SKILL-CONTRIBUTION-GUIDE.md) |

## CI and agent integrations

| Task | Where | Done when |
|---|---|---|
| Example CI configs for GitLab CI, Azure Pipelines, CircleCI that run `forge verify` and archive evidence | `examples/ci/` | each tested in the real CI system, with a link to the run |
| Native plugin packaging (Claude Code plugin, Codex plugin, Gemini extension) following vendor docs | new directories | installed and discovered by the real agent; documented in COMPATIBILITY.md |

## Security

| Task | Where | Done when |
|---|---|---|
| More secret patterns (with false-positive tests) | `src/forge/redaction.py` | tests for both detection and non-detection |
| Windows symlink-escape test on a runner with symlink rights | `tests/security/` | runs in CI on Windows |

## Documentation

| Task | Where | Done when |
|---|---|---|
| Translate GETTING-STARTED | `docs/` | reviewed by a second speaker of the language |
| Tutorials based on real projects | `docs/articles/` | every command and output shown is real |
