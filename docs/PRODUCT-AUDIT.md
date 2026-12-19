# Product Audit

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
| 17 scenarios, 32 deterministic checks, transcript grader | `forge eval run` |
| Seven skill helper scripts | `tests/test_skill_scripts.py` |

## 2. Incomplete features

| Finding | Action |
|---|---|
| No way to tell a new failure from a pre-existing one, although the product promise and the `software-development` skill depend on it | **Fixed:** `forge verify --baseline REF`, `forge compare`, failure names parsed for unittest, Go, cargo, Jest |
| No skills evaluated with a real agent | Open: documented as *Experimental*; contributor task |
| `npx skills add` path untested | Open: documented as *Untested* |
| No PyPI package | Open: needs maintainer decision (name) |

## 3. Broken or misleading documentation

| Finding | Action |
|---|---|
| GETTING-STARTED step 2 copied `__pycache__` into the practice repo, producing a spurious review finding | **Fixed:** replaced by `forge demo create`, which also initialises git |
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
| No quick way to try Forge without your own project | **Fixed:** `forge demo list/create` |
| `forge review` outside git dumped git's own usage text | **Fixed:** plain explanation and alternatives |
| `forge verify` with nothing discoverable gave no next step | **Fixed:** suggests `--cmd -- PROGRAM ARGS` |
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
