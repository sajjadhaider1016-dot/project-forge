# Release Checklist

Status for **0.2.0** as of 2026-12-19. Each item is COMPLETE only when it was executed and the
evidence is named. BLOCKED means it needs the maintainer, credentials or an earlier step.
NOT TESTED means it can be done but has not been. Reuse this file for later versions by resetting
every status.

## Product and quality

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Unit, integration, CLI, schema, security and evaluation tests | COMPLETE | `python -m pytest -q`: 528 passed, 2 skipped (network; POSIX non-root) on Linux with Python 3.11, 3.12 and 3.13 |
| 2 | Lint, format and strict type checks | COMPLETE | `ruff check src tests`, `ruff format --check src tests`, `mypy --platform` linux, win32 and darwin: clean |
| 3 | Skill metadata and scripts | COMPLETE | `forge skills validate --strict`: 15/15 PASS; skill script tests in the suite |
| 4 | Deterministic evaluations | COMPLETE | `forge eval run`: 37/37 PASS (20 scenarios) |
| 5 | Benchmark integrity | COMPLETE | `forge bench validate` and `forge bench selftest`: 10/10 tasks |
| 6 | Demos reproduce | COMPLETE | `python examples/demos/run_demos.py`: 5/5 ok |
| 7 | Documented commands exist; links resolve | COMPLETE | `scripts/check_cli_docs.py`: 0 problems; `check_docs.py`: 0 broken links |
| 8 | Secret scan of shipped folders | COMPLETE | `forge scan secrets` on src, skills, docs, .github, bench, launch, site, examples: PASS |
| 9 | Windows and macOS for the 0.2.0 changes | BLOCKED | Needs the branch pushed so CI runs; 0.1.x passed on both |
| 10 | GitHub Action in a real workflow | BLOCKED | Same; simulated locally (READY exit 0, NOT_READY exit 1) |
| 11 | SARIF upload rendered in GitHub code scanning | NOT TESTED | Needs a pushed workflow run |
| 12 | Real-agent compatibility (agent discovers, activates and follows skills) | NOT TESTED | No signed-in agent available; see [COMPATIBILITY.md](COMPATIBILITY.md) |
| 13 | Real-agent benchmark results | BLOCKED | Needs an agent with credentials (costs API credits) |

## Packaging

| # | Item | Status | Evidence |
|---|---|---|---|
| 14 | Version consistency | COMPLETE | `pyproject.toml`, `src/forge/__init__.py`, `CITATION.cff`: 0.2.0; `forge version` prints 0.2.0 |
| 15 | Metadata: name, author, maintainer, licence, Python range | COMPLETE | Wheel METADATA: `forgecheck`, Sajjad Haider (author and maintainer), Apache-2.0, `>=3.11`, no runtime dependencies |
| 16 | Entry points | COMPLETE | `forge`, `forgecheck`, `project-forge` all run `forge.cli:main` from the installed wheel |
| 17 | Wheel and sdist build and check | COMPLETE | `python -m build`; `twine check --strict`: PASSED |
| 18 | Wheel contents | COMPLETE | 15 skills, 20 scenarios, 10 benchmark tasks, 3 schemas inside the wheel |
| 19 | Clean install from the wheel | COMPLETE | Fresh venv: `forgecheck doctor`, `forge skills validate --strict`, `forge eval run`, `forge bench selftest`, demo B verify all behave as documented |
| 20 | Package name available | COMPLETE | `https://pypi.org/pypi/forgecheck/json` returned 404 on 2026-12-19 |
| 21 | Changelog section dated | BLOCKED | Dated when the maintainer picks the release day |

## Release (maintainer only)

| # | Item | Status | Evidence |
|---|---|---|---|
| 22 | Merge pull request #4 and the 0.2.0 branch | BLOCKED | Maintainer decision |
| 23 | Tag `v0.2.0`; the `release` workflow builds, checks and checksums | BLOCKED | After 22 |
| 24 | Create the PyPI project with trusted publishing, run `release` with `publish=true` | BLOCKED | Maintainer credentials |
| 25 | GitHub release with notes (`launch/release-notes-v0.2.0.md`) and `SHA256SUMS` | BLOCKED | After 23 |
| 26 | `npx skills add sajjadhaider1016-dot/project-forge` | NOT TESTED | Needs Node and network on a test machine |
| 27 | GitHub Pages for `site/` | BLOCKED | Maintainer enables Pages, then runs the `pages` workflow |
| 28 | Docker | NOT APPLICABLE | Forge needs no container |

## After release

| # | Item | Status |
|---|---|---|
| 29 | `pip install forgecheck==0.2.0` in a clean environment; `forge doctor` | BLOCKED (after 24) |
| 30 | Update [COMPATIBILITY.md](COMPATIBILITY.md) and [EVALUATIONS.md](EVALUATIONS.md) with anything newly tested | BLOCKED (after 12, 13) |
