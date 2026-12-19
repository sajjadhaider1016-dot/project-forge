# CLI Reference

`forge` (also installed as `project-forge`, and runnable as `python -m forge`) — version 0.1.0.

## Conventions

- `--json` on any command: one JSON document on stdout; diagnostics go to stderr.
- `--no-color` (or `NO_COLOR=1`): plain output.
- `--evidence-out FILE`: write a `forge.evidence` 1.0 record. The file is validated against the
  schema before it is written, written atomically, and passed through redaction. Parent
  directories are created. A recommended location is `.forge-evidence/` in the project, which
  Forge itself ignores when scanning and reviewing.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | OK / PASS |
| 1 | FAIL — a check ran and failed, or findings at or above the failing severity |
| 2 | Usage error (bad arguments) |
| 3 | ERROR — the tool could not do its job (missing program, timeout, unreadable file, corrupt input) |
| 4 | INCONCLUSIVE or NOT_RUN — nothing proves success |
| 5 | Blocked by the execution policy |
| 130 | Interrupted (Ctrl+C) |
| 141 | Output pipe closed by the reader |

### Status aggregation

`FAIL` beats `ERROR`, which beats `INCONCLUSIVE`/`NOT_RUN`, which beat `PASS`. An empty set of
checks is `NOT_RUN`. A mix of `PASS` and `NOT_RUN` is `INCONCLUSIVE`, never `PASS`.

---

## `forge version`
Prints the Forge version and the evidence, scenario and transcript schema versions.

## `forge doctor [--evidence-out FILE]`
Checks Python ≥ 3.11, git, a writable temporary directory, bundled schemas and bundled skills,
and lists toolchains found on `PATH`. Missing git is a warning, not a failure.

## `forge inspect [PATH] [--max-files N]`
Read-only repository inventory: languages (by file extension), frameworks (only when a manifest
or config file names them; each with its evidence line), manifests, agent instruction files,
CI providers, container files, environment templates (variable **names** only), whether `.env`
files exist (never their contents), test locations, entry points, components, git state, and
discovered commands with their provenance. Runs only read-only git subcommands.

## `forge verify`

```
forge verify [PATH] [--check test|build|lint|typecheck]... [--execute]
             [--allow-repo-scripts] [--allow-install] [--timeout SECONDS]
forge verify [PATH] --execute [--kind LABEL] --cmd -- PROGRAM [ARGS...]
```

- Without `--execute`: prints the plan; every check is `NOT_RUN`; exit 4.
- With `--execute`: runs each discovered command (argv list, no shell, default timeout 600 s,
  stdout/stderr each capped at 256 KiB with the tail kept, process tree killed on timeout).
- Commands defined by repository files (npm scripts, Makefile targets) are `NOT_RUN` unless
  `--allow-repo-scripts`, because they execute arbitrary repository code.
- `--cmd -- ...` runs exactly the argv you give. It is still checked against the policy.
- Test output is parsed (pytest, unittest, Jest, Go, cargo summaries). Exit 0 with zero tests
  collected, or with no recognisable test summary, is `INCONCLUSIVE`.
- Blocked commands (see [SECURITY-MODEL.md](SECURITY-MODEL.md)) exit 5 and are recorded.
- `--baseline REF` (with `--execute`): after the normal run, exports `REF` with `git archive` into
  a temporary directory, runs the same test commands there, and adds a *Regression check* per
  test command: `FAIL` if a test fails now that did not fail at `REF`, `PASS` if every current
  failure also failed at `REF`, `INCONCLUSIVE` if failing test names are unknown. The working
  tree, index and branches are not touched. Untracked files (virtualenvs, `node_modules`) are not
  in the snapshot.
- Child processes run with `PYTHONDONTWRITEBYTECODE=1`, so Python projects do not get
  `__pycache__` directories written by Forge's runs.

## `forge compare BASELINE CURRENT`
Compares the failing test names recorded in two `verify` (or `tests collect`) evidence files and
lists new failures, pre-existing failures and fixed tests. Exit 1 if there are new failures, 0 if
not, 4 if names are missing. Useful when the baseline run happened elsewhere (for example in CI on
`main`).

## `forge demo list` / `forge demo create ID [DIRECTORY]`
Creates a practice repository from a bundled scenario (`ID` is the full id or its letter, e.g.
`B`). The directory is created with git history (a "demo starting state" commit) and is never
overwritten if it exists. Scenarios that need a local server (E) are run with `forge eval run`.

## `forge diff [PATH] [--base REF] [--staged]`
Per-file change summary of the working tree against `HEAD` (or `REF`), including untracked files.
`REF` is validated (no leading `-`).

## `forge review [PATH] [--base REF] [--staged]`
Heuristic review of added lines. Each finding has severity, rule, file:line, the evidence and a
remediation. Exit 1 if any critical or high finding; otherwise 0. Rules include merge-conflict
markers, disabled TLS verification, `shell=True`, `eval`/`exec`, unsafe YAML load, pickle load,
SQL built from strings, `innerHTML`, world-writable modes, debugger statements, skipped tests,
lint suppressions, `pull_request_target`, unpinned GitHub Actions, deleted tests, sensitive files
added, secrets on added lines, code changed without tests, and dependency manifest changes.

## `forge scan secrets [PATH]`
Pattern-based secret scan. Reports file, line, type and severity, never the value. Exit 1 when
anything is found. Detects private keys, AWS, GitHub, GitLab, Slack, Stripe, Google, Anthropic,
OpenAI, npm, PyPI, SendGrid and Twilio tokens, JWTs, bearer tokens, credentials in URLs and
`password=`-style assignments, and flags sensitive filenames.

## `forge redact [FILE]`
Prints the file (or stdin) with secrets replaced by `[REDACTED]`. The count goes to stderr.

## `forge tests collect FILE...`
Normalises JUnit XML, TAP, or pytest/Jest/unittest/Go/cargo summary text into one test result.
XML with `DOCTYPE`/`ENTITY` declarations is rejected. Zero tests, or all skipped, is
`INCONCLUSIVE`.

## `forge probe`

```
forge probe http URL [--expect-status CODES] [--contains TEXT] [--head] [--no-follow] [--timeout S]
forge probe dns HOST [--timeout S]
forge probe tls HOST[:PORT] [--timeout S] [--warn-days N]
```

Only targets you name are contacted. HTTP uses GET (or HEAD), refuses URLs with embedded
credentials, and bypasses proxies for loopback addresses. Wrong status, refused connection,
DNS failure or certificate error is `FAIL`; a timeout is `INCONCLUSIVE`. TLS reports the
certificate subject, issuer, expiry and protocol; expiry within `--warn-days` (default 21) fails.

## `forge validate TARGET [--kind evidence|scenario|transcript|skill] [--strict]`
Validates a file against its schema (kind is inferred from the `schema` field when omitted), or a
skill directory.

## `forge note EVIDENCE --basis BASIS --text TEXT [--source agent|user] [--ref REF]`
Appends a labelled statement to an existing evidence file. `BASIS` is one of `observed`,
`user-provided`, `assumption`, `hypothesis`, `action`, `test-result`, `verified`, `uncertainty`.
Notes are always reported as *not verified by Forge*, whatever the basis says.

## `forge report EVIDENCE... [--format md|text|json] [--release] [--require LIST] [--out FILE]`
Combines evidence files or directories into one report. Output ordering is deterministic.
With `--release`, computes a verdict from the requirements (default `test,secrets,review`;
others: `build`, `lint`, `typecheck`, `http`, `dns`, `tls`):

- `NOT_READY` (exit 1) if any required check failed or errored, or any critical/high finding exists;
- `INCONCLUSIVE` (exit 4) if a required check is missing, not run or inconclusive;
- `READY` (exit 0) only if every requirement has a recorded `PASS`.

Agent and user notes never affect the verdict.

## `forge skills`

```
forge skills list [--dir DIR]
forge skills validate [--dir DIR] [--strict]
forge skills export --agent AGENT[,AGENT...] [--scope project|user] [--dest DIR]
                    [--skill NAME]... [--dir DIR] [--dry-run] [--force]
```

Agents: `claude-code`, `codex`, `gemini-cli`, `cursor`, `github-copilot`, `universal`, `all`.
Export validates each skill first and skips invalid ones (exit 1), refuses symlinked targets,
never overwrites a modified copy without `--force`, and backs up rather than deletes.
`--strict` adds Forge's rules (required sections, no unknown frontmatter fields).

## `forge eval`

```
forge eval list     [--dir DIR] [--scenario ID]...
forge eval validate [--dir DIR] [--scenario ID]...
forge eval run      [--dir DIR] [--scenario ID]... [--timeout S]
forge eval grade    [--dir DIR] [--scenario ID]... [--transcript FILE]
```

See [EVALUATIONS.md](EVALUATIONS.md).
