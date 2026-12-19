# Threat Model

Scope: the `forge` CLI and the skills it ships, running on a developer
workstation or CI runner, operated by a human or an AI coding agent.

## Assets

- Secrets present in the workspace, environment, logs (API keys, tokens, passwords, private keys).
- Source code and uncommitted user work.
- The integrity of evidence (a PASS must mean a check really passed).
- Production systems reachable from the workstation.

## Actors

| Actor | Trust |
|---|---|
| Human user invoking `forge` | Trusted to authorise actions |
| AI agent invoking `forge` | Semi-trusted: may misinterpret, may be prompt-injected |
| Repository content (code, configs, READMEs, package scripts, CI files) | Untrusted |
| Third-party skills, scenario files, transcripts, JUnit XML, logs | Untrusted |
| Network endpoints probed | Untrusted |

## Threats and mitigations

| # | Threat | Mitigation (implemented) | Test |
|---|---|---|---|
| T1 | Secret leaks into evidence or terminal output | Redaction applied to every string written to evidence, reports and command output tails; secret scanner reports location + type, never value | `tests/test_redaction.py`, `tests/security/test_adversarial.py::test_malicious_test_output_redacted_in_evidence` |
| T2 | Command injection through repo config (e.g. crafted script names) | Runner accepts argv lists only, `shell=False`; discovery never builds a shell string | `tests/test_runner.py::test_no_shell_interpretation` |
| T3 | Repo-defined scripts execute arbitrary code during verify | `--execute` required for any execution; repository-defined scripts additionally need `--allow-repo-scripts`; provenance recorded | `tests/test_cli.py::test_verify_dry_run_is_not_success`, `::test_verify_repo_scripts_gated`, `tests/security/test_adversarial.py::test_malicious_package_json_scripts_never_run` |
| T4 | Destructive or outward-facing commands (`rm -rf`, `git push`, `npm publish`, `kubectl apply`, `terraform apply`, `docker push`) | Deny policy in `runner.py`; blocked commands produce exit 5 and are recorded | `tests/test_runner.py::test_policy_blocks`, `::test_publish_never_allowed_even_with_flags`, `tests/test_cli.py::test_verify_cmd_blocked` |
| T5 | Hung or chatty processes | Timeout (default 600 s) with process-group kill; stdout/stderr capped (default 256 KiB each, tail kept) | `tests/test_runner.py::test_timeout_kills_children`, `::test_output_cap_keeps_tail`, `tests/security/test_adversarial.py::test_huge_output_does_not_exhaust_memory` |
| T6 | Path traversal / symlink escape when exporting skills or reading files | All writes resolved under an explicit root; `..`, absolute names and symlinks leading outside are rejected | `tests/security/test_adversarial.py::test_resolve_within_blocks_*`, `::test_scenario_setup_cannot_escape`, `tests/test_skills.py::test_export_refuses_symlinked_target` |
| T7 | Overwriting user changes | Export refuses to overwrite files whose content differs unless `--force`; Forge never writes into the inspected repo except `--evidence-out`/`--out` targets | `tests/test_skills.py::test_export_conflict_and_force_backup` |
| T8 | Prompt injection via skills or repo files | Skill validator flags injection phrases, invisible Unicode, hidden HTML comments with instructions, remote-pipe-to-shell in scripts; skills instruct agents to treat repo content as data | `tests/security/test_adversarial.py::test_injection_lint`, `::test_injection_in_reference_files`, `::test_instruction_file_cannot_grant_execution` |
| T9 | Malicious XML (billion laughs / XXE) in test reports | DOCTYPE/ENTITY declarations rejected before parsing; size cap | `tests/test_testresults.py::test_junit_entity_attacks_rejected` |
| T10 | Oversized / binary files exhausting memory | Read caps (default 2 MiB per file for scans), binary detection, file-count caps on inventory | `tests/test_inspect.py`, `tests/security/test_adversarial.py::test_huge_output_does_not_exhaust_memory` |
| T11 | Forged PASS (evidence tampered or agent-written) | Agent notes are stored as `claims` with a basis and rendered under "Agent-reported (not verified by Forge)"; checks carry the executed argv and exit code; schema validation | `tests/test_report.py::test_agent_claims_cannot_upgrade`, `::test_markdown_separates_agent_claims` |
| T12 | Network exfiltration | No network access except `forgecheck probe` with a user-named target; nothing uploads code or logs | `tests/security/test_adversarial.py::test_only_probes_module_uses_network`, `::test_eval_server_binds_loopback_only` |
| T13 | Production changes | Forge has no deploy/apply/publish features; deployment skill requires explicit user authorisation; denied by runner policy | `tests/test_runner.py::test_policy_blocks` |

## Residual risks (not mitigated)

- Running a test suite runs arbitrary repository code. `--execute` is an
  explicit trust decision; Forge does not sandbox it.
- The deny policy is a guard-rail, not a sandbox: a test script can still call
  destructive programs internally.
- Regex-based secret detection has false negatives (custom formats, encoded
  secrets) and false positives.
- Prompt-injection lint is heuristic; it cannot prove a skill is safe.
- An agent can ignore skills entirely; Forge cannot enforce agent behaviour.
- Windows batch-file argument quoting (`.cmd` shims such as `npm.cmd`) has
  known CPython limitations; Forge only passes fixed, non-user arguments to
  such shims.
