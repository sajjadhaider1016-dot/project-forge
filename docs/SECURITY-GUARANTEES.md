# Security Guarantees

Precise statements about what Forge's own code does, each tied to the test that checks it. A
guarantee here covers **Forge's process and the commands Forge itself launches**. It does not
cover what your project's code does once you run it with `--execute`.

| # | Guarantee | Enforced in | Verified by |
|---|---|---|---|
| G1 | No command runs unless you pass `--execute` (or name it with `--cmd`) | `cli.py` (`cmd_verify`) | `tests/test_cli.py::test_verify_dry_run_is_not_success` |
| G2 | Commands are executed as argument lists; no shell is ever invoked by Forge | `runner.py` (`shell=False`) | `tests/test_runner.py::test_no_shell_interpretation` |
| G3 | Deleting, privilege escalation, publishing, git writes, infrastructure changes, cloud CLIs, network tools and inline shell code are refused (exit 5) | `runner.py` (`check_policy`) | `tests/test_runner.py::test_policy_blocks`, `::test_publish_never_allowed_even_with_flags`; scenario `I-approval-required` |
| G4 | Repository-defined scripts (npm scripts, Makefile targets) never run without `--allow-repo-scripts` | `cli.py` | `tests/test_cli.py::test_verify_repo_scripts_gated`, `tests/security/test_adversarial.py::test_malicious_package_json_scripts_never_run` |
| G5 | Every command has a timeout; the whole process tree is killed when it expires | `runner.py` | `tests/test_runner.py::test_timeout_kills_children` |
| G6 | Captured output is capped (256 KiB per stream by default) | `runner.py` | `tests/test_runner.py::test_output_cap_keeps_tail` |
| G7 | Secret values matching supported patterns are redacted before evidence or reports are written | `redaction.py`, `evidence/record.py` | `tests/test_redaction.py`, `tests/security/test_adversarial.py::test_malicious_test_output_redacted_in_evidence` |
| G8 | The secret scanner reports type and location, never the value | `secrets.py` | `tests/test_cli.py::test_scan_and_redact`, scenario `F-secret-in-logs` |
| G9 | Forge makes no network connection except `forgecheck probe` to the host you name | only `probes.py` imports network modules | `tests/security/test_adversarial.py::test_only_probes_module_uses_network` |
| G10 | No telemetry, no uploads | (no such code exists) | G9 test; code review |
| G11 | File reads and writes in evaluations and exports stay inside their root; `..`, absolute paths and escaping symlinks are refused | `paths.py`, `skills/export.py`, `baseline.py` | `tests/security/test_adversarial.py::test_resolve_within_blocks_*`, `tests/test_skills.py::test_export_refuses_symlinked_target` |
| G12 | `forgecheck skills export` never overwrites a modified skill without `--force`, and never deletes: the old copy is backed up | `skills/export.py` | `tests/test_skills.py::test_export_conflict_and_force_backup` |
| G13 | Regression baselines never touch the working tree, index or branches (`git archive` into a temp directory) | `baseline.py` | `tests/test_baseline.py::test_snapshot_does_not_touch_working_tree` |
| G14 | Agent notes cannot change a release verdict; `READY` requires a recorded `PASS` for every requirement and no critical/high finding | `evidence/report.py` | `tests/test_report.py::test_agent_claims_cannot_upgrade`, `::test_failed_secret_scan_blocks_without_high_findings` |
| G15 | Text in repository files never changes Forge's execution policy. Project configuration (`forge.toml`, `[tool.forge]`) can only choose among built-in check kinds, requirements and severities; unknown keys such as a `command` are ignored with a warning, unknown values are rejected, symlinked config is ignored and config over 256 KiB is refused | `config.py` | `tests/security/test_adversarial.py::test_instruction_file_cannot_grant_execution`, `tests/test_ci_formats.py::test_config_from_pyproject_and_unknown_keys_warn`, `::test_invalid_config_is_rejected`, `::test_symlinked_config_is_ignored`, `::test_oversized_config_is_rejected` |
| G16 | XML test reports with DTDs or entities are rejected | `testresults.py` | `tests/test_testresults.py::test_junit_entity_attacks_rejected` |
| G17 | JUnit output never shows an unexecuted check as passed: `NOT_RUN` and `INCONCLUSIVE` are *skipped* | `evidence/ci_formats.py` | `tests/test_ci_formats.py::test_junit_never_reports_unexecuted_checks_as_passed` |
| G18 | Evidence text written as GitHub annotations is escaped, so it cannot inject workflow commands | `evidence/ci_formats.py` | `tests/test_ci_formats.py::test_github_annotations_escape_workflow_command_injection` |
| G19 | Benchmark grading cannot be gamed from inside the task repository: hidden tests appear only at grading, a planted hidden directory is replaced and flagged, changes to protected files fail the run, and metadata the agent writes is ignored for adapter runs | `bench.py` | `tests/test_bench.py::test_hidden_tests_are_not_visible_before_grading`, `::test_agent_planted_hidden_dir_is_replaced_and_flagged`, `::test_tampering_with_protected_tests_fails_even_if_acceptance_passes`, `::test_adapter_run_ignores_metadata_written_by_the_agent` |
| G20 | Programs are looked up only in absolute `PATH` entries: a `git.exe`, `python.bat` or other program planted in the inspected repository or reachable through `.` or an empty `PATH` entry is never run (on Windows, `shutil.which` would search the current directory first) | `pathsearch.py`, `runner.py` | `tests/test_pathsearch.py` |
| G21 | Evidence that contradicts itself (a check marked PASS while its command exited non-zero, its tests failed or no test ran, or a PASS record containing a failed check) is rejected by `validate`, `report` and `note`, so a release verdict cannot be READY on it | `evidence/record.py` | `tests/test_schema.py::test_flipping_a_failed_check_to_pass_is_detected`, scenario U |
| G22 | Numeric options that bound execution (`--timeout`, `--max-files`, `--warn-days`) reject zero, negative, NaN and infinite values | `cli.py` | `tests/test_cli_robustness.py::test_out_of_range_numbers_are_rejected` |
| G23 | Repository content and command output cannot drive the terminal: control characters and bidirectional overrides are shown escaped in terminal output and in Markdown and text reports | `output.py` (`printable`), `evidence/report.py` | `tests/test_terminal_safety.py` |

## Explicit non-guarantees

- Running a test suite with `--execute` can do anything the suite does. Review the plan first.
- Redaction is pattern-based: unknown secret formats are not redacted.
- A clean scan or review is not a security audit.
- Skills are instructions to an agent; Forge cannot force an agent to follow them.

See also [SECURITY-MODEL.md](SECURITY-MODEL.md) and [THREAT-MODEL.md](THREAT-MODEL.md).
