# Launch Readiness Report

> **Historical record.** This page describes an earlier state of the project and is kept for
> traceability. For the current state see [PRODUCTION-READINESS-REPORT.md](PRODUCTION-READINESS-REPORT.md)
> and [FINAL-IMPLEMENTATION-REPORT.md](FINAL-IMPLEMENTATION-REPORT.md).

Date: 2026-12-19. Commit: the head of the `launch-readiness` work (see git log). Statuses:
`PASS` (executed and passed), `FAIL` (executed and failed, or a blocking problem), `INCONCLUSIVE`
(executed, result not decisive), `NOT_TESTED` (not executed). No check is `PASS` without having
been run.

Environment for local runs: Linux container, Python 3.13 (dev) and 3.11 (clean install), git 2.43.

## Verdict: **NOT READY for a broad launch** (ready for early adopters)

The product works and the claims in the README are backed by evidence. A broad launch (Hacker
News, Reddit) should wait for the two blockers below, because they are the first things a skeptical
reader will hit.

### Blockers

1. **Name collision** (`forge` vs Foundry's `forge`): users with Foundry installed run the wrong
   tool. *Decided 2026-12-19:* keep the brand, publish as `forgecheck`, and install a `forgecheck`
   command next to `forge` (0.2.0 work). Launch posts should mention `forgecheck`.
2. **No real-agent evaluation.** The central promise ("skills make agents behave better") is
   untested. At least one recorded, graded run per headline scenario with one agent is needed.

### Should-fix before launch (maintainer actions in GitHub settings)

- Upload `assets/social-preview.png` (Settings → General → Social preview).
- Enable Discussions (SUPPORT.md links to it conditionally).
- Create the labels listed in [COMMUNITY-GUIDE.md](COMMUNITY-GUIDE.md) (7 of 10 are missing).
- Merge or close the three Dependabot PRs (the new workflows already use those versions).

## Quality gate

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Automated tests | PASS locally (385 passed, 2 skipped); CI: NOT_TESTED for the new workflows until pushed | `pytest -q -rs`; skips: POSIX non-root permission test (container runs as root), public-network probe test |
| 2 | Lint and type checks | PASS | `ruff check`, `ruff format --check` (56 files), `mypy` strict for Linux, win32 and darwin: no issues |
| 3 | Skill metadata | PASS | `forgecheck skills validate --strict`: 12/12; skill template also passes |
| 4 | CLI commands | PASS | every command exercised by tests; `scripts/check_cli_docs.py`: 0 problems across README, docs, examples, launch, skills |
| 5 | Clean installation | PASS (Linux) | `pip install git+file://…` into a fresh Python 3.11 venv; `version`, `doctor`, `demo create`, `verify`, `skills validate --strict`, `eval run` all as expected. Windows/macOS clean install: previous CI run PASS; new job NOT_TESTED until pushed |
| 6 | Windows compatibility | PASS for 0.1.0 code (Windows 11 PC + CI); NOT_TESTED for today's changes | today's changes include `git archive`/tar extraction and `forgecheck demo`; covered by the new Windows CI jobs once pushed |
| 7 | Documentation links | PASS | `check_docs.py .`: 0 broken links outside deliberately broken fixtures |
| 8 | GitHub workflows | PASS (review); NOT_TESTED (execution) | least-privilege permissions, SHA-pinned actions, `persist-credentials: false`, no `pull_request_target`; not yet run on GitHub |
| 9 | Security controls | PASS | adversarial tests pass; secret scan of `src`, `skills`, `docs`, `.github`, `launch`, `examples`, `assets`, `templates`, `scripts`: 0 findings; see [SECURITY-GUARANTEES.md](SECURITY-GUARANTEES.md) |
| 10 | Demonstrations | PASS | `examples/demos/run_demos.py`: 5/5 with documented exit codes |
| 11 | Screenshots vs actual output | PASS | README and article excerpts copied from `examples/demos/*/output.txt`; the social preview shows illustrative status lines, not a claimed run |
| 12 | Placeholder content | PASS | grep for placeholder patterns: only intentional template text (`templates/skill`) and a test fixture string |
| 13 | License | PASS | Apache-2.0 `LICENSE`; `pyproject.toml` `license = "Apache-2.0"`; contributions licensed under Apache-2.0 per CONTRIBUTING |
| 14 | Package metadata | PASS | name, version 0.1.0, Python ≥3.11, URLs, keywords, classifiers; wheel builds and includes skills and scenarios |
| 15 | Public claims supported by evidence | PASS with caveats | README status table marks agent behaviour *Not yet tested*, `npx skills add` *Untested*, PyPI *Planned*; competitive claims cite sources and avoid "first/only" |
| 16 | Real-agent evaluation | NOT_TESTED | blocker 2 |
| 17 | Name decision | FAIL | blocker 1 |

## What changed in this round

See [PRODUCT-AUDIT.md](PRODUCT-AUDIT.md) for the findings and the CHANGELOG `Unreleased` section
for the list. Highlights: regression attribution (`--baseline`, `compare`), `forgecheck demo`, five
recorded demos, two correctness fixes found by the demos and the self-scan, split CI with security
scanning, and the trust and community documentation.

## Actions requiring maintainer approval

| Action | Why it needs you |
|---|---|
| Push this work to `main` (or merge a PR) | Changes the public repository |
| Create labels, enable Discussions, upload social preview | Repository settings |
| Choose the final name; rename package/command if changing | Product identity; breaking for early users |
| Publish to PyPI | Irreversible public release; needs your PyPI account |
| Post the launch drafts in `launch/` | Public statements under your name |
| Add `FUNDING.yml` | Must reference funding accounts you own |
