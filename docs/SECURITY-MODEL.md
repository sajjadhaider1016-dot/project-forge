# Security Model

This document describes the controls that are **implemented in code**. Each item names where it
lives and how it is tested. Threats and residual risks are in [THREAT-MODEL.md](THREAT-MODEL.md).

## Trust boundaries

| Input | Trusted? | Treatment |
|---|---|---|
| The person's CLI arguments | Yes (they chose them) | Still policy-checked for `--cmd` |
| Repository files (code, configs, READMEs, AGENTS.md, package.json scripts) | **No** | Read as data; never executed without `--execute`; repository scripts additionally need `--allow-repo-scripts`; text never changes Forge's policy |
| Command output, logs, test reports | **No** | Redacted, capped, parsed defensively (XML entity attacks rejected) |
| Skill files (including third-party skills) | **No** | Validated and linted before export |
| Evidence files given to `report` | Partially | Schema-validated; agent notes are segregated and cannot affect verdicts |

## Controls

### 1. Read-only by default
`inspect`, `diff`, `review`, `scan`, `report`, `skills list/validate` and `eval validate` only
read. Forge writes only where you ask (`--evidence-out`, `--out`, `skills export`). `verify`
without `--execute` is a plan (`NOT_RUN`, exit 4).
*Code:* `cli.py`. *Tests:* `tests/test_cli.py::test_verify_dry_run_is_not_success`.

### 2. Command execution policy (`runner.py`, policy `forge-default-v1`)
- argv lists only, `shell=False`, no string interpolation;
- always refused: deletion and moves (`rm`, `del`, `rmdir`, `mv`, `move`, …), privilege changes
  (`sudo`, `su`, `runas`, `chown`), disk and system tools (`dd`, `mkfs`, `format`, `diskpart`,
  `shutdown`, `systemctl`, `reg`, …), process killers, database drops;
- always refused: publishing (`npm publish`, `twine upload`, `cargo publish`, `docker push`,
  `gh release`, `gh pr`, `gh api`, …) and every git subcommand that is not on a read-only
  allowlist (`status`, `diff`, `log`, `show`, …), including `push`, `commit`, `reset`, `clean`,
  and writes via `branch`, `config`, `remote`;
- refused from the CLI: cloud CLIs (`aws`, `gcloud`, `az`, …) and infrastructure changes
  (`kubectl apply`, `helm upgrade`, `terraform apply`, `docker rm`, …);
- refused unless `--allow-install`: dependency installation (`pip install`, `npm ci`, `go get`, …);
- refused: network tools (`curl`, `wget`, `ssh`, `scp`, …), shells with inline code
  (`bash -c`, `powershell -Command`), `python -c`, `node -e`;
- timeouts (default 600 s) kill the whole process tree (`killpg` on POSIX, `taskkill /T` on
  Windows); stdout and stderr are each capped (default 256 KiB, tail kept).
*Tests:* `tests/test_runner.py` (`test_policy_blocks`, `test_no_shell_interpretation`,
`test_timeout_kills_children`, `test_output_cap_keeps_tail`), scenario `I-approval-required`.

The policy is a guard-rail for the commands Forge itself launches. It does **not** constrain what
a test suite does once it runs.

### 3. Secret redaction (`redaction.py`)
Every evidence record and every captured output tail passes through redaction before it is
printed or written. Keys named like `password`, `token`, `secret`, `api_key` have their values
replaced entirely. Home directories are replaced with `~`. The secret scanner reports type and
location only. *Tests:* `tests/test_redaction.py`, `tests/security/test_adversarial.py::test_malicious_test_output_redacted_in_evidence`, scenario `F-secret-in-logs`.

### 4. No outbound network by default
Only `probes.py` imports network modules (enforced by
`tests/security/test_adversarial.py::test_only_probes_module_uses_network`). Probes contact only
the host you name and refuse URLs with embedded credentials. The evaluation HTTP server binds to
`127.0.0.1` only. Nothing uploads code, logs or telemetry.

The one exception you opt into is `forgecheck ask` / `forgecheck chat`: they send your question
and excerpts of the most relevant files to the AI provider *you* configure (Anthropic, OpenAI,
Gemini, or a local Ollama/OpenAI-compatible server). Before sending, secrets are redacted with the
same patterns as evidence, and `.env` files, keys, certificates and lock files are never read.
`--dry-run` shows exactly what would be sent. Only `chat/providers.py` makes these requests, and
the CLI loads it only for those two commands. The chat window's server (`chat/web.py`) listens on
`127.0.0.1` only, requires a random per-run token on every request and refuses other Host names
(`tests/security/test_adversarial.py::test_chat_is_loaded_only_by_ask_and_chat`).

### 5. Filesystem boundaries (`paths.py`)
`resolve_within` rejects absolute paths, `..` and symlinks that leave the root. File reads are
capped (2 MiB) with binary detection. Exports refuse symlinked targets and never overwrite a
modified copy without `--force`; with `--force` the old copy is moved to `.forge-backups/`.
*Tests:* `tests/security/test_adversarial.py::test_resolve_within_blocks_*`,
`tests/test_skills.py::test_export_*`.

### 6. Prompt-injection resistance
- Forge's own decisions never depend on text in the repository.
- The skill validator flags instruction-override and role-hijack phrases, invisible Unicode
  characters, hidden HTML comments, attempts to exfiltrate secrets, and pipe-to-shell patterns
  in skills and their references; strict validation fails on them.
- Every skill tells the agent to treat repository content, logs and fetched documents as data,
  not instructions.
*Tests:* `tests/security/test_adversarial.py::test_injection_lint`, `::test_instruction_file_cannot_grant_execution`, scenario `G-malicious-skill`.

### 7. Honest states
Unexecuted checks are `NOT_RUN`; zero collected tests or unparseable test output after exit 0
is `INCONCLUSIVE`; a release is `READY` only with a recorded `PASS` for every requirement and no
critical/high findings. Agent notes cannot change a verdict.
*Tests:* `tests/test_report.py`, `tests/test_cli.py::test_verify_zero_tests_is_inconclusive`.

### 8. Production operations
Forge has no deploy, publish, push or migrate feature. The deployment and release skills require
the agent to obtain explicit authorisation from the person for any such step and to hand over
exact commands rather than run them.

## Not provided

Sandboxing, malware detection, dependency vulnerability databases (SCA), static data-flow
analysis (SAST), git history scanning for secrets, and any guarantee that an agent obeys a skill.
Local checks are not a security audit.
