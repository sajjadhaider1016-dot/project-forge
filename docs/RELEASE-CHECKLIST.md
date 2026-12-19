# Release Checklist

Status for **0.2.0rc1** as of 2026-12-19 (branch `forge-final`). An item is COMPLETE only when it
was executed and the evidence is named. BLOCKED means it needs the owner, credentials or an earlier
step. NOT TESTED means it can be done but has not been. Reuse this file for later versions by
resetting every status.

## Product and quality

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Unit, integration, CLI, schema, security and evaluation tests | COMPLETE | `python -m pytest -q`: 614 passed, 2 skipped (network; POSIX non-root) on Linux with Python 3.11, 3.12 and 3.13 |
| 2 | Lint, format and strict type checks | COMPLETE | `ruff check src tests`, `ruff format --check src tests`, `mypy --platform` linux, win32, darwin: clean |
| 3 | Skill metadata and scripts | COMPLETE | `forgecheck skills validate --strict`: 15/15; every script runs and answers `--help` (`tests/test_skill_scripts.py`) |
| 4 | Deterministic evaluations | COMPLETE | `forgecheck eval run`: 39/39 PASS (21 scenarios) |
| 5 | Benchmark integrity | COMPLETE | `forgecheck bench selftest`: 10/10 tasks |
| 6 | Demos reproduce | COMPLETE | `python examples/demos/run_demos.py`: 7/7 |
| 7 | Documented commands exist; links resolve | COMPLETE | `scripts/check_cli_docs.py`: 0 problems; `check_docs.py`: 0 broken links |
| 8 | Secret scan of shipped folders | COMPLETE | `forgecheck scan secrets` on src, skills, docs, .github, bench/tasks, launch, site, examples: PASS |
| 9 | Licence and attribution audit | COMPLETE | Canonical Apache appendix, `NOTICE`, repository-wide search: no AI credited as author ([report §11](FINAL-IMPLEMENTATION-REPORT.md#11-founder-and-copyright-attribution)) |
| 9a | Security review with regression tests | COMPLETE | [SECURITY-REVIEW.md](SECURITY-REVIEW.md): S1–S8 fixed; bandit 0 high; pip-audit no known vulnerabilities |
| 9b | Robustness of every command (bad arguments, missing files, spaces and Unicode in paths) | COMPLETE | `tests/test_cli_robustness.py`: 34 tests |
| 10 | Windows and macOS for the production-readiness round | COMPLETE | PR 6 at `57c4e8f`: 26/26 checks green on Ubuntu, Windows and macOS |
| 11a | GitHub Action steps against example projects | COMPLETE | `tests/test_action_local.py`: 6 tests (READY, NOT_READY, fail-on never, INCONCLUSIVE, rejected input, no `${{ }}` in scripts) |
| 11 | GitHub Action in another repository's workflow | NOT TESTED | Runs in this repository's self-test and the local step tests only |
| 12 | SARIF upload rendered in GitHub code scanning | NOT TESTED | Needs a pushed workflow run |
| 13 | Real-agent discovery and activation | NOT TESTED | No signed-in agent available; [COMPATIBILITY.md](COMPATIBILITY.md) |
| 14 | Real-agent benchmark results | BLOCKED | Needs the owner's agent accounts and credits; [REAL-AGENT-EVALUATION-REPORT.md](REAL-AGENT-EVALUATION-REPORT.md) |

## Packaging

| # | Item | Status | Evidence |
|---|---|---|---|
| 15 | Version consistency | COMPLETE | `pyproject.toml`, `src/forge/__init__.py`, `CITATION.cff`: 0.2.0rc1; `forgecheck --version` prints `forgecheck 0.2.0rc1` |
| 16 | Metadata: name, author, maintainer, licence, Python range | COMPLETE | Wheel METADATA: `forgecheck`, Sajjad Haider (author and maintainer), `Apache-2.0`, `LICENSE` + `NOTICE`, `>=3.11`, no runtime dependencies |
| 17 | Entry points | COMPLETE | `forge`, `forgecheck`, `project-forge` run from the installed wheel |
| 18 | Wheel and sdist build and check | COMPLETE | `python -m build`; `twine check --strict`: PASSED |
| 19 | Wheel contents | COMPLETE | 15 skills with 9 scripts, 21 scenarios, 10 benchmark tasks, 3 schemas |
| 20 | Clean install from the wheel | COMPLETE | Fresh Python 3.11 venv: `forgecheck doctor`, skills 15/15, `forgecheck eval run`, `forgecheck bench selftest`, all 7 demos; sdist in a fresh Python 3.12 venv: same checks; `pip uninstall` removes all three commands |
| 21 | Quickstart works as written | COMPLETE | Every [QUICKSTART.md](QUICKSTART.md) command run in a fresh venv |
| 22 | `npx skills add sajjadhaider1016-dot/project-forge` | COMPLETE | `skills` 1.11.0, `-a claude-code`: 15 skills, byte-identical to `main` |
| 23 | Package name available | COMPLETE | `https://pypi.org/pypi/forgecheck/json` returned 404 on 2026-12-19 |
| 24 | Changelog section dated | BLOCKED | Dated on release day |

## Release (owner only)

| # | Item | Status | Evidence |
|---|---|---|---|
| 25 | Push the production-readiness commits to PR 6; green CI; merge | BLOCKED | Pushed and green (26/26); merge needs the owner |
| 26 | PyPI two-factor authentication; add the trusted publisher (`forgecheck`, `sajjadhaider1016-dot/project-forge`, `release.yml`, environment `pypi`) | BLOCKED | Owner's PyPI account |
| 27 | Tag `v0.2.0rc1`; run `release` with `publish=true` | BLOCKED | After 25 and 26 |
| 28 | GitHub release with notes and `SHA256SUMS` | BLOCKED | After 27 |
| 29 | GitHub Pages for `site/` | BLOCKED | Owner enables Pages |
| 30 | Docker image | NOT APPLICABLE | Forge needs no container |

## After release

| # | Item | Status |
|---|---|---|
| 31 | `pip install --pre forgecheck` in a clean environment; `forgecheck doctor` | BLOCKED (after 27) |
| 32 | Update [COMPATIBILITY.md](COMPATIBILITY.md) and the evaluation report with anything newly tested | BLOCKED (after 13, 14) |
