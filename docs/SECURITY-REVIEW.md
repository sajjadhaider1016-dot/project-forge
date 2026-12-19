# Security review

Review of Project Forge 0.2.0rc1 on 2026-12-19 (branch `forge-final`). It records what was
checked, with which tool or test, what was found and what was done. It is not a certificate:
passing these checks does not make Forge, or a project Forge inspects, secure. The protections
themselves are listed with their tests in [SECURITY-GUARANTEES.md](SECURITY-GUARANTEES.md); the
attacker model is in [THREAT-MODEL.md](THREAT-MODEL.md).

## Scope and method

| Method | Tool / version | Run |
|---|---|---|
| Static analysis of `src/` | bandit 1.9.4 (`bandit -r src`) | locally, this review |
| Static analysis in CI | CodeQL (Python), `security.yml` | on every push and pull request; PR #6 run green |
| Known vulnerabilities, dependencies | pip-audit 2.10.1 against PyPI/OSV advisories | locally, this review; also in `security.yml` |
| Licences of every installed development dependency | pip-licenses | locally, this review |
| Secret scan of everything shipped | `forgecheck scan secrets` on src, skills, docs, .github, bench/tasks, launch, site, examples | locally, this review |
| Manual review | reading the code paths below | this review |
| Adversarial tests | `tests/security/` and targeted tests named below | every CI run |

## Findings and remediation

| # | Severity | Finding | Fix | Regression test |
|---|---|---|---|---|
| S1 | High (Windows) | Program lookup used `shutil.which`, which on Windows searches the **current directory** before `PATH`, and on all platforms honours relative `PATH` entries. Forge is normally started inside the repository it inspects, so a repository could ship `git.exe` or `python.bat` and Forge would run it, even for the read-only `inspect` and `diff`. | New `forge/pathsearch.py` searches absolute `PATH` entries only; used by the runner and every git lookup. Relative program paths are resolved against the command's own working directory. | `tests/test_pathsearch.py` (fails on the old code) |
| S2 | High (integrity) | Evidence files edited after the fact were accepted. Flipping a failed check's status to `PASS` produced a `READY` release verdict even though the record still showed exit code 1 and a failed test. | `load_evidence` rejects records that contradict themselves (PASS with a non-zero exit, failed or zero tests, or a PASS record containing a failed check). `validate`, `report` and `note` all use it. | `tests/test_schema.py::test_flipping_a_failed_check_to_pass_is_detected`; evaluation scenario U |
| S3 | High (false success) | `--baseline` called a failing test "fixed" when it had only been skipped or deleted. | Reported as "not confirmed fixed"; the regression check is `INCONCLUSIVE`. | `tests/test_baseline.py::test_compare_skipped_failure_is_not_called_fixed`; demo 7 |
| S4 | Medium | Windows process-tree kill ran `taskkill` by bare name, so the same lookup issue applied. | Uses `%SystemRoot%\System32\taskkill.exe`. | covered by the Windows CI job (code path only runs on Windows) |
| S5 | Low | `--timeout` accepted 0, negative, NaN and infinite values; `--max-files` accepted negative values. | Range-checked argument types; exit 2 with a message. | `tests/test_cli_robustness.py::test_out_of_range_numbers_are_rejected` |
| S6 | Low | `assert` used for a runtime check in `bench.py` and `skills/export.py` (removed under `python -O`). | Replaced with explicit errors. | existing bench and export tests |
| S7 | Low (usability of a security tool) | The secret scanner reported 140 findings in 2,344 files of popular, secret-free packages (requests, urllib3, pytest, mypy, cryptography, twine, keyring, rich, docutils, pygments, idna, packaging): type annotations on password parameters, token variables assigned a class name, colours and version ranges. Too much noise hides real findings. | Unquoted code references are skipped; quoted literals and end-of-line values in `.env`/YAML are still reported. Now 7 findings on the same files (2 are real hard-coded test passwords in keyring's test helpers). | `tests/test_redaction.py::test_code_that_only_names_secrets_is_not_reported`, `::test_real_secret_assignments_are_still_found` |
| S8 | Medium (terminal injection) | Text from the inspected repository was printed to the terminal unchanged: a file holding `ESC ] 0 ; … BEL` or `ESC [ 2 J` could retitle the window, clear the screen or conceal text in `scan secrets` and `review` output, and a bidirectional override could reorder a line. Found by putting such a file in a test repository. | Terminal output, error messages and Markdown/text reports pass through `output.printable`, which shows control characters and bidirectional overrides as `\x1b`/`\u202e`; only Forge's own colour codes are kept. JSON output was already escaped. | `tests/test_terminal_safety.py` |

## bandit results after the fixes

12 findings, 0 high. Each was read:

| Finding | Location | Disposition |
|---|---|---|
| B404/B603 subprocess use | `runner.py`, `baseline.py` | Intended. Argument lists only, `shell=False`, policy-checked, resolved via `pathsearch` |
| B202 `tarfile.extractall` | `baseline.py` | Members are validated (no links, devices or paths outside the snapshot) and the `data` filter is used where available |
| B405/B314 ElementTree | `testresults.py`, `ci_formats.py` | JUnit XML containing `<!DOCTYPE` or `<!ENTITY` is rejected before parsing (G16); `ci_formats.py` only writes XML |
| B105 "hard-coded password" | `output.py`, `redaction.py`, `states.py` | False positives: a colour code, the scanner's own keyword list and the status string `PASS` |

## Dependencies and licences

- Runtime dependencies: **none** (Python standard library only), so there is no runtime supply
  chain to audit.
- Development dependencies (39 packages installed for tests, lint, types and builds): pip-audit
  found **no known vulnerabilities** on 2026-12-19.
- Licences: Apache-2.0, MIT, BSD and MIT-0, plus docutils (BSD/GPL/public domain, a dependency of
  `twine`). None of them is distributed with Forge.
- GitHub Actions are pinned to full commit SHAs; Dependabot proposes updates.

## Areas reviewed by hand

| Area | Result |
|---|---|
| Command execution | Argument lists, no shell, deny policy, dry run by default, explicit opt-in for repository scripts and installs, timeouts with process-tree kill, output caps |
| File operations, path traversal, symlinks | Paths resolved and contained; symlinked skills and files refused; tar members validated |
| Temporary files | `tempfile.mkdtemp`/`TemporaryDirectory`, removed in `finally` blocks |
| Environment variables | Values are never written to evidence; only names from templates are read |
| Secret exposure and logging | Redaction runs before anything is written or printed; S7 improved precision without lowering the tests' recall cases |
| Configuration parsing | `tomllib`; types validated; configuration cannot add commands |
| Untrusted project content, prompt injection | Skills treat repository text as data; `skills validate --strict` rejects injection phrases, invisible Unicode and escaping references |
| Git operations | Read-only subcommands; baseline uses `git archive` into a temporary directory and never touches the working tree |
| CI and the GitHub Action | Workflows default to `contents: read`; Action inputs reach scripts through environment variables, never `${{ }}` interpolation (asserted by `tests/test_action_local.py`); unknown check kinds and severities are rejected; annotations are escaped (G18) |
| Network | Only `probe` makes requests, only to targets the user names; no telemetry |

## Not covered

- No external penetration test or third-party audit.
- Forge is not a sandbox: running a project's tests runs that project's code with your privileges.
- Evidence is not signed. S2 catches contradictions, not a forger who edits every field consistently.
- Review rules are line heuristics; no data-flow analysis.
- The secret scanner is pattern-based; recall was tested on the cases in `tests/test_redaction.py`
  and the evaluation fixtures, not on a labelled corpus.
