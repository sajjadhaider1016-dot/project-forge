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
| G9 | Forge makes no network connection except `forge probe` to the host you name | only `probes.py` imports network modules | `tests/security/test_adversarial.py::test_only_probes_module_uses_network` |
| G10 | No telemetry, no uploads | (no such code exists) | G9 test; code review |
| G11 | File reads and writes in evaluations and exports stay inside their root; `..`, absolute paths and escaping symlinks are refused | `paths.py`, `skills/export.py`, `baseline.py` | `tests/security/test_adversarial.py::test_resolve_within_blocks_*`, `tests/test_skills.py::test_export_refuses_symlinked_target` |
| G12 | `forge skills export` never overwrites a modified skill without `--force`, and never deletes: the old copy is backed up | `skills/export.py` | `tests/test_skills.py::test_export_conflict_and_force_backup` |
| G13 | Regression baselines never touch the working tree, index or branches (`git archive` into a temp directory) | `baseline.py` | `tests/test_baseline.py::test_snapshot_does_not_touch_working_tree` |
| G14 | Agent notes cannot change a release verdict; `READY` requires a recorded `PASS` for every requirement and no critical/high finding | `evidence/report.py` | `tests/test_report.py::test_agent_claims_cannot_upgrade`, `::test_failed_secret_scan_blocks_without_high_findings` |
| G15 | Text in repository files never changes Forge's policy | Forge reads no configuration from the inspected repository | `tests/security/test_adversarial.py::test_instruction_file_cannot_grant_execution` |
| G16 | XML test reports with DTDs or entities are rejected | `testresults.py` | `tests/test_testresults.py::test_junit_entity_attacks_rejected` |

## Explicit non-guarantees

- Running a test suite with `--execute` can do anything the suite does. Review the plan first.
- Redaction is pattern-based: unknown secret formats are not redacted.
- A clean scan or review is not a security audit.
- Skills are instructions to an agent; Forge cannot force an agent to follow them.

See also [SECURITY-MODEL.md](SECURITY-MODEL.md) and [THREAT-MODEL.md](THREAT-MODEL.md).
