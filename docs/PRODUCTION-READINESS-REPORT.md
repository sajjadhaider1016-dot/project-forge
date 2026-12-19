# Production-readiness report

Project Forge 0.2.0rc1, branch `forge-final` (pull request #6), 2026-12-19. Created and founded by
Sajjad Haider. Every row below names the command or run that produced it. "Qualified" means the
item cannot be fully verified from the build environment and the limitation is stated.

## Verdict

**RELEASE CANDIDATE — EXTERNAL VALIDATION PENDING.** The implementation is complete and everything
that can be executed in the build environment passes. It is not yet a production (stable) release,
because two external gates remain:

1. **This round's changes have not run on Windows and macOS.** They run in CI as soon as the
   commits are pushed to pull request #6, which needs the owner's approval. The previous head of
   the same pull request passed all 26 CI checks on Ubuntu, Windows and macOS.
2. **No real AI agent has been evaluated.** The harness is complete; running it needs the owner's
   agent accounts and spends credits ([REAL-AGENT-EVALUATION-REPORT.md](REAL-AGENT-EVALUATION-REPORT.md)).

Recommendation: publish **0.2.0rc1** as a release candidate once gate 1 is green. Ship 0.2.0
stable after at least one real-agent benchmark run with and without the skills.

## Release gate

| Requirement | Status | Evidence |
|---|---|---|
| Core functionality | Verified | 614 tests; 39/39 deterministic evaluation checks; 7/7 demos |
| CLI | Verified | Every command run; `tests/test_cli_robustness.py` (missing files, bad numbers, bad config, spaces and Unicode in paths, JSON output, large trees); `scripts/check_cli_docs.py`: 0 problems |
| Skills | Validated | `forgecheck skills validate --strict`: 15/15; every helper script runs and answers `--help` |
| Agent integrations | Qualified | File format and export layout tested for 7 agents; `npx skills add` tested once (Claude Code layout). Discovery and behaviour **not tested** ([COMPATIBILITY.md](COMPATIBILITY.md)) |
| Unit tests | Passing | `python -m pytest -q`: 614 passed, 2 skipped (reasons in [TESTING.md](TESTING.md)) on Python 3.11, 3.12 and 3.13 |
| Integration tests | Passing | CLI and fixture-repository tests inside the suite above |
| End-to-end tests | Passing | `python examples/demos/run_demos.py`: 7/7; quickstart run in a fresh venv |
| Security checks | Completed, findings resolved or disclosed | [SECURITY-REVIEW.md](SECURITY-REVIEW.md): 3 high, 1 medium, 3 low fixed with regression tests; bandit 0 high; pip-audit 0 known vulnerabilities; CodeQL green on the previous PR head |
| Packaging | Verified | `python -m build`; `twine check --strict` PASSED; wheel and sdist contents inspected |
| Clean installation | Verified | Wheel in fresh Python 3.11 venv; sdist in fresh Python 3.12 venv; `forgecheck doctor`, skills, evals, bench self-test; uninstall removes the commands and the package |
| Linux | Verified | Local runs above; CI (Ubuntu, Python 3.11–3.14) on the previous PR head |
| Windows | Qualified | CI on the previous PR head green; this round needs the push. Earlier: 0.1.0 on a real Windows 11 PC |
| macOS | Qualified | CI on the previous PR head green; this round needs the push |
| GitHub Action | Qualified | The Action's own shell steps run locally against example projects (`tests/test_action_local.py`: passing change READY, broken change NOT_READY and a failed step, `fail-on: never`, missing evidence INCONCLUSIVE, rejected input); the self-test workflow ran it on Ubuntu, Windows and macOS runners; not yet used by any other repository |
| Real-agent evaluation | Marked unavailable | No runs; exact commands and missing prerequisites in the evaluation report |
| Documentation | Consistent | Command and link checks pass; outdated reports carry a "historical record" banner; demo outputs regenerate from real runs |
| Licence | Audited | Canonical Apache 2.0 text; ownership in `NOTICE`; dependency licences reviewed |
| Founder attribution | Correct | Sajjad Haider as founder, creator, owner and lead developer in README, NOTICE, package metadata, CITATION, MAINTAINERS, skills and site; no AI credited |
| Release artifacts | Built and inspected | `forgecheck-0.2.0rc1-py3-none-any.whl`, `forgecheck-0.2.0rc1.tar.gz` |
| Final regression suite | Passing | Same as unit tests, re-run after the last change |

## What changed in this round

| Change | Why |
|---|---|
| Program lookup ignores the current directory and relative `PATH` entries | A repository could plant `git.exe` or `python.bat` and have Forge run it on Windows |
| Self-contradicting evidence is rejected | A hand-edited `PASS` produced a `READY` verdict |
| `--baseline` no longer calls a skipped or deleted failing test fixed | That was a false success |
| Numeric options are range-checked; missing files exit 2 | Bad input produced silent acceptance or the wrong exit code |
| Secret scanner skips code references | 140 false findings on 2,344 files of popular packages became 7 |
| `forgecheck` is the documented command | `forge` clashes with Foundry and ForgeCode; `forge` and `project-forge` remain aliases, so nothing breaks |
| Demo READMEs are regenerated from the recorded output | Embedded outputs had drifted from the real CLI |
| Removed the 0.1.0 example output in `docs/examples/`; banners on historical reports | Contradicted the current release |

## How to reproduce

```bash
git clone https://github.com/sajjadhaider1016-dot/project-forge.git && cd project-forge
git checkout forge-final
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest -q
forgecheck skills validate --strict && forgecheck eval run && forgecheck bench selftest
python examples/demos/run_demos.py
python -m build && python -m twine check --strict dist/*
```

## What the owner needs to do

| Action | Unblocks |
|---|---|
| Approve pushing this round to pull request #6 | Gate 1 (Windows and macOS CI) |
| Run the benchmark with Claude Code and Codex, or approve running it on your PC | Gate 2 |
| Enable two-factor authentication on PyPI, then approve publishing 0.2.0rc1 | The release candidate on PyPI |
| Update the GitHub repository description (it still says "12 Agent Skills") | Accurate public metadata |
