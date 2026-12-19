# Progress Log

Working notes so the next maintainer session can continue without repeating work. Newest first.

## 2026-12-19: release-candidate round (same branch, local; not pushed)

- Added opt-in format/audit/package checks, git-clean and other release requirements, 8 review
  rules with impact text, probe header and final-URL checks, scanner fix for quoted sentences.
- Docs: WORKFLOW.md, EVIDENCE-SCHEMA.md, MAINTAINERS.md, RELEASE-CHECKLIST.md with real statuses,
  FINAL-IMPLEMENTATION-REPORT.md (recommendation: release candidate only).
- Tests: 528 passed on Python 3.11, 3.12 and 3.13 (Linux).

## 2026-12-19: 0.2.0 work (branch `forge-v0.2`, local; not pushed)

Built on the trust and adoption round (pull request #4, branch `launch-readiness`).

Done:
- Engine: JUnit/SARIF/GitHub annotation output, project configuration, configurable release
  gate, more ecosystems, Windsurf export, `pytest -q` parsing fix.
- `forgecheck bench` with 10 tasks; selftest 10/10.
- Skills: dependency-review, incident-investigation, architecture-decisions (15 total), scenarios
  R, S, T (37 deterministic checks).
- GitHub Action (`action.yml`), example workflows, release workflow (build, check, checksums;
  publishing manual and gated), Pages workflow (manual).
- Docs: configuration, CI, ecosystems, benchmarks, release process, FAQ, name evaluation,
  tutorials, 30-day growth plan; launch drafts updated; static page in `site/`.
- Version 0.2.0 in `pyproject.toml` and `src/forge/__init__.py`; demo outputs re-recorded.

Open, needs the maintainer:
- Name decided 2026-12-19: keep the Project Forge brand, publish to PyPI as `forgecheck`
  (command `forgecheck` added next to `forge` and `project-forge`). PyPI upload still needs approval.
- Push and merge; enable Pages and Discussions; create labels; upload the social preview.
- Real-agent benchmark runs (cost API credits; the agent must be signed in on the machine).

Not done yet:
- Action, SARIF upload and the new scenarios have not run on GitHub-hosted Windows/macOS.
- Test-count parsing for .NET, Maven/Gradle, PHPUnit, RSpec, Swift.

## 2026-12-19: final completion round (branch `forge-final`, not pushed)

- Fixed: `--baseline`/`compare` called a skipped or deleted failing test "fixed"; now "not confirmed fixed", INCONCLUSIVE.
- Added: inspect reports package managers, infrastructure and security-sensitive paths; demos 6 and 7; `--help` on every skill script.
- Licence: canonical Apache appendix restored; ownership in `NOTICE`.
- Docs: FINAL-PRODUCT-AUDIT, QUICKSTART, SKILLS, REAL-AGENT-EVALUATION-REPORT, compatibility matrix by level, release checklist, final report.
- Tested `npx skills add` (skills 1.11.0): works.
- Open: real-agent runs, Windows/macOS CI for this round (needs push), PyPI publish (owner 2FA + approval).
