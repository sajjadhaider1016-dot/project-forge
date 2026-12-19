# Product Audit

> **Historical record.** This page describes an earlier state of the project and is kept for
> traceability. For the current state see [PRODUCTION-READINESS-REPORT.md](PRODUCTION-READINESS-REPORT.md)
> and [FINAL-IMPLEMENTATION-REPORT.md](FINAL-IMPLEMENTATION-REPORT.md).

Audit of the published repository at commit `1cb3f19` (2026-12-19), before the trust and adoption
work. Each finding says what was found, how, and what happened to it. "Fixed" items link to the
change; open items are tracked in [LAUNCH-READINESS-REPORT.md](LAUNCH-READINESS-REPORT.md).

Method: read every skill, script, CLI command and document; ran the full test suite, the
evaluations, the five new demos and the CLI against empty and non-git directories as a first-time
user would; ran Forge's own secret scanner over its own source and docs; checked every command
mentioned in the docs against the real CLI.

## 1. Features that genuinely work

| Feature | Evidence |
|---|---|
| CLI on Linux, Windows, macOS | 8/8 CI jobs green on the first run; 359 passed on a real Windows 11 PC |
| Dry-run-by-default verify, execution policy, timeouts, output caps | `tests/test_runner.py`, `tests/test_cli.py`, scenario I |
| Five-state evidence, redaction, Markdown/JSON reports, release verdict | `tests/test_report.py`, `tests/test_schema.py`, scenario Q |
| Twelve skills, strict validation, injection lint, export to five agent layouts | `tests/test_skills.py`, scenario G |
| 17 scenarios, 32 deterministic checks, transcript grader | `forgecheck eval run` |
| Seven skill helper scripts | `tests/test_skill_scripts.py` |

## 2. Incomplete features

| Finding | Action |
|---|---|
| No way to tell a new failure from a pre-existing one, although the product promise and the `software-development` skill depend on it | **Fixed:** `forgecheck verify --baseline REF`, `forgecheck compare`, failure names parsed for unittest, Go, cargo, Jest |
| No skills evaluated with a real agent | Open: documented as *Experimental*; contributor task |
| `npx skills add` path untested | Open: documented as *Untested* |
| No PyPI package | Open: needs maintainer decision (name) |

## 3. Broken or misleading documentation

| Finding | Action |
|---|---|
| GETTING-STARTED step 2 copied `__pycache__` into the practice repo, producing a spurious review finding | **Fixed:** replaced by `forgecheck demo create`, which also initialises git |
| README badge and docs pointed at the single `ci.yml` workflow | **Fixed:** split workflows, badges updated |
| Docs mentioned a `--sandbox` option for verify (not implemented) as if it might exist | **Fixed:** reworded as an unimplemented idea; docs/CLI consistency now checked in CI |
| No single place listing limitations, or what is tested vs experimental | **Fixed:** [KNOWN-LIMITATIONS.md](KNOWN-LIMITATIONS.md), README status table |

## 4. Security weaknesses

| Finding | Severity | Action |
|---|---|---|
| Secret scanner's assignment rule matched across line breaks (`class SecretMatch:` + next line) and flagged type hints, dict keys, regex source and prose: 19 false positives across Forge's own `src`, `skills` and `docs` | Medium (noise hides real findings; blocked using the scanner in CI) | **Fixed**, with 10 regression tests; now 0 findings on `src`, `skills`, `docs` |
| Child Python processes wrote `__pycache__` into the inspected repository, and a same-second, same-size edit could run stale bytecode (found by demo 2) | Medium (wrong verification result; writes into a "read-only" inspection) | **Fixed:** `PYTHONDONTWRITEBYTECODE=1` for commands Forge runs; test added |
| No dependency audit or static analysis in CI | Low (no runtime dependencies) | **Fixed:** pip-audit and CodeQL workflow |
| Evidence files are unsigned | Low | Open: roadmap (hash chain) |
| Symlink protections untested on Windows | Low | Open: documented |

## 5. Onboarding problems

| Finding | Action |
|---|---|
| No quick way to try Forge without your own project | **Fixed:** `forgecheck demo list/create` |
| `forgecheck review` outside git dumped git's own usage text | **Fixed:** plain explanation and alternatives |
| `forgecheck verify` with nothing discoverable gave no next step | **Fixed:** suggests `--cmd -- PROGRAM ARGS` |
| `forge` with no arguments gave no starting point | **Fixed:** help ends with a three-command start and the docs link |
| README's first screen did not show how to try it | **Fixed:** three-command try-it block |

## 6. Missing competitive advantages

Regression attribution (now added) and real-agent evaluation results (still missing). The second
is the most important open item: without it, "skills improve agent behaviour" is a hypothesis.

## 7. Unnecessary complexity

None found that should be removed. The runtime remains standard-library only. The single CI
workflow was split for clarity, not size.

## 8. Barriers to adoption

1. Name collision with Foundry's `forge` (users with Foundry installed get the wrong command).
2. Not on PyPI (`pip install git+…` works but is less familiar).
3. No proof with real agents.
4. No GitHub Discussions, labels or social preview yet (need maintainer action in settings).

## 9. Missing community infrastructure

| Item | Action |
|---|---|
| SUPPORT.md, skill proposal template, skill template, community guide, contributor roadmap, skill contribution process | **Added** |
| Issue labels from the brief | Planned; created only with maintainer approval (they change the live repository) |
| FUNDING.yml | **Not added:** it must name real funding accounts the maintainer owns; an empty or invented one would be a placeholder |
| Discussions | Needs a settings change by the maintainer |

## Audit 2 (version 0.2 work, 2026-12-19)

A second pass at commit `9ffe147` (the trust and adoption round), against the product goal
"the engineering verification layer for AI coding agents". Method: re-read the CLI and engine,
ran every command against the fixtures and against Forge itself, compared the docs with `--help`,
and checked the name against PyPI, npm and existing developer tools.

| Finding | Severity | Action |
|---|---|---|
| A passing `pytest -q` run (summary without `=` framing) was reported `INCONCLUSIVE`, and failing runs were parsed only by accident | High (wrong result for the most common Python setup) | **Fixed**, with regression tests |
| No way to measure whether the skills help a real agent; only synthetic transcripts | High (the main claim was unproven) | **Built** `forgecheck bench`: 10 tasks with hidden tests, tamper checks, adapter. **Open:** no real-agent runs yet |
| CI systems could not display Forge results natively | Medium | **Fixed:** JUnit, SARIF, GitHub annotations, a composite GitHub Action, example workflows |
| Release requirements were hard-coded | Medium | **Fixed:** `forge.toml` / `[tool.forge]`, `--block-on` |
| Ecosystem detection covered seven ecosystems | Medium | **Extended** to Swift, Dart/Flutter, C/C++ (CMake), PHP tests, Terraform, Helm and more frameworks; parsing still limited (see [ECOSYSTEMS.md](ECOSYSTEMS.md)) |
| No skills for dependency review, incident investigation or architecture decisions | Medium | **Added**, each with a script or template and an evaluation scenario |
| Windsurf supports Agent Skills but had no export target | Low | **Added** |
| The PyPI name `project-forge` belongs to an unrelated project; `forge` is also the command of Foundry and ForgeCode | High for distribution | **Open:** evidence and options in [NAME-EVALUATION.md](NAME-EVALUATION.md); needs the maintainer's decision |
| No release automation | Medium | **Added** a build/check workflow; publishing is manual and gated |
