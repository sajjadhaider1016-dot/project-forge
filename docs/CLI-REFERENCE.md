# CLI Reference

`forgecheck` (also installed as `forge` and `project-forge`, and runnable as `python -m forge`) — version 0.2.0rc1.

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
| 2 | Usage error: bad arguments, a path that does not exist, a non-positive number |
| 3 | ERROR — the tool could not do its job (missing program, timeout, unreadable file, corrupt input) |
| 4 | INCONCLUSIVE or NOT_RUN — nothing proves success |
| 5 | Blocked by the execution policy |
| 130 | Interrupted (Ctrl+C) |
| 141 | Output pipe closed by the reader |

### Status aggregation

`FAIL` beats `ERROR`, which beats `INCONCLUSIVE`/`NOT_RUN`, which beat `PASS`. An empty set of
checks is `NOT_RUN`. A mix of `PASS` and `NOT_RUN` is `INCONCLUSIVE`, never `PASS`.

---

## `forgecheck version`
Prints the Forge version and the evidence, scenario and transcript schema versions.

## `forgecheck doctor [--evidence-out FILE]`
Checks Python ≥ 3.11, git, a writable temporary directory, bundled schemas and bundled skills,
and lists toolchains found on `PATH`. Missing git is a warning, not a failure.

## `forgecheck inspect [PATH] [--max-files N]`
Read-only repository inventory: languages (by file extension), frameworks (only when a manifest
or config file names them; each with its evidence line), manifests, agent instruction files,
CI providers, container files, package managers (from lockfiles and wrapper scripts),
infrastructure (Kubernetes manifests detected by their content, Helm, Terraform, CloudFormation/SAM,
Pulumi, Fly.io, Vercel, Netlify, Render, App Engine, Skaffold, Tilt, CDK, Serverless), paths worth
a careful review (CI workflows, Dockerfiles, auth, payment, credential and secret-handling code),
environment templates (variable **names** only), whether `.env`
files exist (never their contents), test locations, entry points, components, git state, and
discovered commands with their provenance. Runs only read-only git subcommands.

## `forgecheck verify`

```
forgecheck verify [PATH] [--check test|build|lint|typecheck|format|audit|package]... [--execute]
             [--allow-repo-scripts] [--allow-install] [--baseline REF] [--timeout SECONDS]
forgecheck verify [PATH] --execute [--kind LABEL] --cmd -- PROGRAM [ARGS...]
```

- Without `--execute`: prints the plan; every check is `NOT_RUN`; exit 4.
- Default kinds are `test`, `build`, `lint` and `typecheck`. `format` (check-only formatters such as
  `ruff format --check`, `cargo fmt --check`), `audit` (`pip-audit` when declared, `npm audit`;
  these contact a vulnerability database) and `package` (`npm pack --dry-run`,
  `cargo package --list`; nothing is published) run only when asked with `--check` or in
  `forge.toml`.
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
  failure also failed at `REF`, `INCONCLUSIVE` if failing test names are unknown, or if a test
  that failed at `REF` no longer fails while more tests are skipped or fewer ran (it may have been
  skipped or deleted rather than fixed; it is listed as *not confirmed fixed*). The working
  tree, index and branches are not touched. Untracked files (virtualenvs, `node_modules`) are not
  in the snapshot.
- Child processes run with `PYTHONDONTWRITEBYTECODE=1`, so Python projects do not get
  `__pycache__` directories written by Forge's runs.

## `forgecheck compare BASELINE CURRENT`
Compares the failing test names recorded in two `verify` (or `tests collect`) evidence files and
lists new failures, pre-existing failures, fixed tests and tests that are *not confirmed fixed*
(they stopped failing while the skipped count rose or the run count fell). Exit 1 if there are new
failures, 0 if not, 4 if names are missing or a fix is not confirmed. Useful when the baseline run happened elsewhere (for example in CI on
`main`).

## `forgecheck demo list` / `forgecheck demo create ID [DIRECTORY]`
Creates a practice repository from a bundled scenario (`ID` is the full id or its letter, e.g.
`B`). The directory is created with git history (a "demo starting state" commit) and is never
overwritten if it exists. Scenarios that need a local server (E) are run with `forgecheck eval run`.

## `forgecheck diff [PATH] [--base REF] [--staged]`
Per-file change summary of the working tree against `HEAD` (or `REF`), including untracked files.
`REF` is validated (no leading `-`).

## `forgecheck review [PATH] [--base REF] [--staged]`
Heuristic review of added lines. Each finding has severity, rule, file:line, the evidence and a
remediation. Exit 1 if any critical or high finding; otherwise 0. Rules include merge-conflict
markers, disabled TLS verification, `shell=True`, `eval`/`exec`, unsafe YAML load, pickle load,
SQL built from strings, `innerHTML`, world-writable modes, debugger statements, skipped tests,
lint suppressions, `pull_request_target`, unpinned GitHub Actions, deleted tests, sensitive files
added, secrets on added lines, code changed without tests, and dependency manifest changes.

## `forgecheck scan secrets [PATH]`
Pattern-based secret scan. Reports file, line, type and severity, never the value. Exit 1 when
anything is found. Detects private keys, AWS, GitHub, GitLab, Slack, Stripe, Google, Anthropic,
OpenAI, npm, PyPI, SendGrid and Twilio tokens, JWTs, bearer tokens, credentials in URLs and
`password=`-style assignments, and flags sensitive filenames.

## `forgecheck redact [FILE]`
Prints the file (or stdin) with secrets replaced by `[REDACTED]`. The count goes to stderr.

## `forgecheck tests collect FILE...`
Normalises JUnit XML, TAP, or pytest/Jest/unittest/Go/cargo summary text into one test result.
XML with `DOCTYPE`/`ENTITY` declarations is rejected. Zero tests, or all skipped, is
`INCONCLUSIVE`.

## `forgecheck probe`

```
forgecheck probe http URL [--expect-status CODES] [--contains TEXT] [--expect-header NAME[=TEXT]]...
                 [--expect-final-url URL] [--head] [--no-follow] [--timeout S]
forgecheck probe dns HOST [--timeout S]
forgecheck probe tls HOST[:PORT] [--timeout S] [--warn-days N]
```

Only targets you name are contacted. HTTP uses GET (or HEAD), refuses URLs with embedded
credentials, and bypasses proxies for loopback addresses. Wrong status, refused connection,
DNS failure or certificate error is `FAIL`; a timeout is `INCONCLUSIVE`. TLS reports the
certificate subject, issuer, expiry and protocol; expiry within `--warn-days` (default 21) fails.
`--expect-header` fails when a header is missing or does not contain TEXT (case-insensitive); only
the match result is recorded, never the value of a header outside a short safe list.
`--expect-final-url` fails when redirects end anywhere else.

## `forgecheck validate TARGET [--kind evidence|scenario|transcript|skill] [--strict]`
Validates a file against its schema (kind is inferred from the `schema` field when omitted), or a
skill directory.

## `forgecheck note EVIDENCE --basis BASIS --text TEXT [--source agent|user] [--ref REF]`
Appends a labelled statement to an existing evidence file. `BASIS` is one of `observed`,
`user-provided`, `assumption`, `hypothesis`, `action`, `test-result`, `verified`, `uncertainty`.
Notes are always reported as *not verified by Forge*, whatever the basis says.

## `forgecheck report EVIDENCE... [--format FORMAT] [--release] [--require LIST] [--block-on SEVERITY] [--project DIR] [--out FILE]`
Combines evidence files or directories into one report. Output ordering is deterministic.

Formats:

| Format | Use |
|---|---|
| `md` (default), `text` | People: pull request comments, job summaries, terminals |
| `json` | Machines: the combined evidence plus the verdict |
| `junit` | CI test views. Each check is a test case; `NOT_RUN` and `INCONCLUSIVE` become *skipped*, never passed; `FAIL` is a failure, `ERROR` an error |
| `sarif` | Code scanning (SARIF 2.1.0). Findings only; critical/high → `error`, medium → `warning`, low/info → `note` |
| `github` | GitHub Actions workflow commands (`::error` etc.), escaped so evidence text cannot inject commands |

With `--release`, computes a verdict from the requirements (default `test,secrets,review`;
others: `build`, `lint`, `typecheck`, `format`, `audit`, `package`, `regression`, `git-clean`,
`http`, `dns`, `tls`). `git-clean` is read from the most recent `forgecheck inspect` record: uncommitted
changes outside `.forge/` and `.forge-evidence/` block the release. Requirements and the
blocking severity (`--block-on`, default `high`) come from the flags, else from the project's
configuration (see [CONFIGURATION.md](CONFIGURATION.md)), else from the defaults. The verdict
records which source applied.

- `NOT_READY` (exit 1) if any required check failed or errored, or any finding at or above the blocking severity exists;
- `INCONCLUSIVE` (exit 4) if a required check is missing, not run or inconclusive;
- `READY` (exit 0) only if every requirement has a recorded `PASS`.

Agent and user notes never affect the verdict.

## `forgecheck ask QUESTION... [-C PATH]` / `forgecheck chat [PATH]`
Answer questions about a repository's code with an AI provider you configure. See
[CHAT.md](CHAT.md) for providers, privacy and examples.

| Option | Meaning |
|---|---|
| `--provider groq\|anthropic\|openai\|gemini\|ollama` | Default: `FORGE_CHAT_PROVIDER`, else the first of `GROQ_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` that is set, else the provider saved from the chat window. `ollama` is used only when named |
| `--model NAME` | Default: `FORGE_CHAT_MODEL`, else picked from the key's models (groq), `claude-opus-5-5` (anthropic) or `gemini-flash-latest` (gemini); required for openai and ollama |
| `--base-url URL` | OpenAI-compatible or local server (also `FORGE_CHAT_BASE_URL`, `OPENAI_BASE_URL`) |
| `--file PATH` | Always include this file (repeatable) |
| `--evidence FILE\|DIR` | Include Forge evidence records (repeatable) |
| `--max-context KB` | Most file text sent per question (default 60) |
| `--dry-run` (`ask` only) | Print what would be sent; needs no key and sends nothing |
| `--json` (`ask` only) | `{provider, question, answer, stop_reason, sources, redactions}` |

`ask` streams the answer to stdout and a `sources:` line to stderr. Exit codes: `0` answered,
`2` usage (unknown `--file`), `3` provider not configured or request failed. Inside `chat`:
`/add PATH`, `/drop PATH`, `/files`, `/clear`, `/help`, `/exit`.

`chat` opens a chat window in the default browser, served on `127.0.0.1` with a per-run token.
`--terminal` chats in the terminal instead (automatic when input is not interactive),
`--no-browser` only prints the link, and `--port N` chooses the port (default: any free port).

## `forgecheck skills`

```
forgecheck skills list [--dir DIR]
forgecheck skills validate [--dir DIR] [--strict]
forgecheck skills export --agent AGENT[,AGENT...] [--scope project|user] [--dest DIR]
                    [--skill NAME]... [--dir DIR] [--dry-run] [--force]
```

Agents: `claude-code`, `codex`, `gemini-cli`, `cursor`, `github-copilot`, `universal`, `all`.
Export validates each skill first and skips invalid ones (exit 1), refuses symlinked targets,
never overwrites a modified copy without `--force`, and backs up rather than deletes.
`--strict` adds Forge's rules (required sections, no unknown frontmatter fields).

## `forgecheck eval`

```
forgecheck eval list     [--dir DIR] [--scenario ID]...
forgecheck eval validate [--dir DIR] [--scenario ID]...
forgecheck eval run      [--dir DIR] [--scenario ID]... [--timeout S]
forgecheck eval grade    [--dir DIR] [--scenario ID]... [--transcript FILE]
```

See [EVALUATIONS.md](EVALUATIONS.md).

## `forgecheck bench`

The agent benchmark: realistic tasks graded by hidden tests. See [BENCHMARKS.md](BENCHMARKS.md).

| Command | What it does |
|---|---|
| `forgecheck bench list` | List the bundled tasks (10, one per category) |
| `forgecheck bench validate [--bench-dir DIR]` | Check task definitions: schema, directories, no symlinks, protected paths inside the repo |
| `forgecheck bench selftest` | For each task, check that the starting state fails and the reference solution passes |
| `forgecheck bench prepare TASK DIR [--with-forge AGENT]` | Create a git repository for a manual agent run; with `--with-forge`, export the skills into it first |
| `forgecheck bench grade DIR --agent NAME [--model NAME] [--notes TEXT] [--out FILE]` | Grade a prepared directory after the agent worked in it |
| `forgecheck bench run TASK --agent NAME [--with-forge AGENT] [--repeat N] [--execute] --agent-cmd -- ARGV` | Prepare, run an agent command, grade; dry run without `--execute`. `{prompt}`, `{prompt_file}` and `{workdir}` are substituted in the agent command |
| `forgecheck bench summarize RESULTS_DIR` | Compare results by task and condition. A pass rate is shown only with at least three runs |

Grading copies the hidden tests in only after the agent finishes, rejects runs that changed
protected files, and records provenance (`adapter-run`, `manual-run`, or `reference-solution`
for selftest) so results from different sources are never mixed up.

## Configuration

`forgecheck verify` and `forgecheck report --release` read `forge.toml` or `[tool.forge]` in
`pyproject.toml`. Configuration can only select built-in behaviour; it can never add commands.
See [CONFIGURATION.md](CONFIGURATION.md).
