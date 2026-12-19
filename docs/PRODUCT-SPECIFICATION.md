# Project Forge — Product Specification

Status: v0.1.0 (initial implementation). This document defines scope and the
exact command contracts. Anything not listed here is out of scope for 0.1.

## 1. Problem

AI coding agents routinely report "tests pass", "build fixed" or "ready to
ship" without having run anything, or after running something unrelated.
Skill collections tell agents to verify, but leave verification to the agent's
own narrative. Forge pairs engineering procedures (skills) with a small,
deterministic CLI that produces machine-readable evidence, so that a human (or
another tool) can check what was actually observed.

## 2. Product statement

"The evidence-driven engineering toolkit for AI coding agents."

Forge is:

1. Agent Skills (twelve in 0.1.0, fifteen in 0.2.0) (open `SKILL.md` format) covering the delivery workflow
   from discovery to release readiness.
2. A local, stdlib-only Python CLI (`forge`) that inspects repositories, runs
   verification commands under an explicit execution policy, and records
   evidence.
3. A versioned evidence schema with five verification states and redaction.
4. An evaluation engine: scenario definitions, fixture repositories,
   deterministic tool-level checks and rule-based grading of recorded agent
   transcripts.

Forge is not: an agent, a hosted service, a dashboard, an LLM client, a
security scanner replacement, or a skill marketplace.

## 3. Principles

- **No unverified success claims.** PASS is only recorded for a check that
  executed and met its criterion. NOT_RUN, skipped and unknown never count as
  PASS.
- **Read-only by default.** Commands that execute project code require
  `--execute`. Network probes run only when the user names a target.
- **Local-first.** No network, API key, Docker or background service is
  required. Python 3.11+ standard library only at runtime.
- **Untrusted input.** Repository files, logs, skill files and transcripts are
  data. Nothing read from a repository can widen Forge's permissions.

## 4. Verification states

| State | Meaning |
|---|---|
| `PASS` | The check executed and its success criterion was observed. |
| `FAIL` | The check executed and its criterion was not met. |
| `INCONCLUSIVE` | The check executed but the result cannot be interpreted (e.g. no tests collected, unparseable output). |
| `NOT_RUN` | The check was planned or known but not executed (dry run, missing tool, skipped). |
| `ERROR` | Forge or the environment failed while trying (timeout, permission denied, crash). |

Aggregation (`forge.evidence.aggregate_status`):
FAIL if any FAIL → else ERROR if any ERROR → else INCONCLUSIVE if any
INCONCLUSIVE or NOT_RUN → else PASS if at least one PASS → else NOT_RUN.
States are never converted into a score.

## 5. Exit codes (all commands)

| Code | Meaning |
|---|---|
| 0 | Command completed; for verification commands, overall status PASS. |
| 1 | Verification completed with status FAIL (or validation found errors). |
| 2 | Usage error (bad arguments, unknown command). |
| 3 | ERROR: Forge could not complete the operation (I/O, permission, timeout). |
| 4 | INCONCLUSIVE or NOT_RUN: nothing failed, but nothing was proven either. |
| 5 | Blocked by policy (e.g. a denied command, path outside workspace). |

Informational commands (`version`, `inspect`, `skills list`, `diff`) exit 0
when they complete. Warnings never change the exit code; errors do.

## 6. Command contracts

Every command accepts `--json` (machine-readable output on stdout, diagnostics
on stderr) and `--no-color`. Commands that produce evidence accept
`--evidence-out FILE` to write a schema-valid evidence record.

| Command | Inputs | Output | Side effects |
|---|---|---|---|
| `forgecheck version` | – | version, schema versions | none |
| `forgecheck doctor` | – | environment checks (python, git, toolchains, writable temp) | none |
| `forgecheck inspect [PATH]` | repo path | metadata, languages, frameworks (with evidence), manifests, git state, discovered commands, instruction files | reads files; runs `git` read-only subcommands |
| `forgecheck verify [PATH] [--check KIND]... [--execute] [--allow-repo-scripts] [--timeout S]` | repo path | plan or executed checks with states | **without `--execute`: none (plan, exit 4)**. With `--execute`: runs discovered commands under policy |
| `forgecheck verify --cmd -- ARGV...` | explicit argv | one executed check | runs the user-supplied argv (still subject to the deny policy) |
| `forgecheck diff [PATH] [--base REF] [--staged]` | git repo | per-file change summary | `git diff` read-only |
| `forgecheck review [PATH] [--base REF]` | git repo | heuristic findings with severity, file:line, evidence, remediation | read-only |
| `forgecheck scan secrets [PATH]` | path | findings (values redacted) | read-only |
| `forgecheck redact [FILE\|-]` | text | redacted text | none |
| `forgecheck tests collect FILE...` | JUnit XML / TAP / pytest or jest summary text | normalized test results | none |
| `forgecheck probe http URL [--expect-status N] [--contains TEXT]` | URL | status, timing, TLS info, verdict | one HTTP(S) request |
| `forgecheck probe dns HOST` / `forgecheck probe tls HOST[:PORT]` | host | resolution / certificate facts | DNS lookup / TLS handshake |
| `forgecheck validate FILE\|DIR [--kind evidence\|scenario\|skill]` | file | schema problems | none |
| `forgecheck note EVIDENCE --basis B --text T` | evidence file | appends an agent claim with explicit basis | writes the given evidence file |
| `forgecheck report EVIDENCE... [--format md\|json\|text] [--release] [--out FILE]` | evidence files | combined report; with `--release` a READY / NOT_READY / INCONCLUSIVE verdict | writes `--out` only if given |
| `forgecheck skills list [--dir D]` | skills dir | name, description, files | none |
| `forgecheck skills validate [--dir D] [--strict]` | skills dir | problems per skill incl. security lint | none |
| `forgecheck skills export --agent A [--dest D \| --scope user] [--dry-run] [--force]` | agent id | files written | writes into the agent's documented skills directory; refuses to overwrite modified files without `--force` |
| `forgecheck eval list\|validate\|run\|grade` | scenarios dir / transcript | scenario validation, deterministic checks, transcript grades | `run` copies fixtures into a temp dir only |

## 7. Out of scope (0.1)

Dashboards, SaaS backends, hosted evaluation, LLM API calls, automatic
dependency installation, automatic push/merge/publish/deploy, plugin
marketplaces (use the existing `skills` CLI), full SAST/SCA scanning.

## 8. Success criteria

See `docs/IMPLEMENTATION-PLAN.md` §Definition of done and the final
`docs/IMPLEMENTATION-REPORT.md` for what was actually achieved.
