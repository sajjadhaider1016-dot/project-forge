<p align="center">
  <img src="assets/logo.svg" alt="Project Forge" width="360">
</p>

<p align="center">
  <strong>The engineering control system for AI coding agents.</strong><br>
  Make AI-generated engineering work verifiable, repeatable and accountable.<br>
  <sub>Created and founded by Sajjad Haider.</sub>
</p>

<p align="center">
  <a href="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/tests.yml/badge.svg"></a>
  <a href="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/security.yml"><img alt="security" src="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/security.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-blue.svg">
  <img alt="Runtime dependencies: none" src="https://img.shields.io/badge/runtime%20dependencies-none-brightgreen.svg">
</p>

**What it is.** `forgecheck`, a small local CLI that actually runs your project's checks and records
what happened as structured, redacted evidence, plus fifteen open
[Agent Skills](https://github.com/agentskills/agentskills) that give coding agents (Claude Code,
Codex, Gemini CLI, Cursor, GitHub Copilot, Windsurf) disciplined engineering procedures. It plugs
into CI as a GitHub Action or any pipeline, and ships a benchmark for measuring whether an agent
really finishes engineering tasks.

**The problem.** Agents say "all tests pass" when nothing ran, count skipped checks as success,
"fix" failures that were already there, and paste secrets into reports. Reviewers are left
reconstructing the truth from a chat log.

**Why care.** Forge keeps five states apart (`PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_RUN`, `ERROR`)
and never turns "not run" into success. It tells you whether a failure is **new or pre-existing**,
refuses destructive or publishing commands, and computes a release verdict only from checks it ran
itself. It is local-first: no account, no API key, no network, no Docker, no runtime dependencies.

**Try it in a minute:**

```bash
pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
forgecheck demo create B && cd api-regression     # a small API with a real regression
forgecheck verify . --check test --execute        # FAIL: 2 passed, 1 failed, recorded as evidence
```

> Status: 0.2.0rc1 (release candidate), not on PyPI yet. The benchmark harness is ready, but no real-agent
> results have been published yet; see [what is and isn't tested](#tested-supported-experimental).

## Contents

- [What you get](#what-you-get)
- [Install](#install)
- [Quick start](#quick-start)
- [Ask questions about your code](#ask-questions-about-your-code)
- [Demos](#demos)
- [Use it in CI](#use-it-in-ci)
- [Benchmark: does it help agents?](#benchmark-does-it-help-agents)
- [CLI](#cli)
- [Configuration](#configuration)
- [Supported ecosystems](#supported-ecosystems)
- [Skills](#skills)
- [Supported agents](#supported-agents)
- [How it works](#how-it-works)
- [Security](#security)
- [Tested, supported, experimental](#tested-supported-experimental)
- [How Forge compares](#how-forge-compares)
- [Contributing](#contributing) · [Roadmap](#roadmap) · [Founder and maintainer](#founder-and-maintainer) · [License](#license)

## What you get

| | |
|---|---|
| **Engineering skills** | 15 agent-independent procedures: discovery, requirements, architecture decisions, planning, development, systematic debugging, testing, code review, security, dependency review, CI/CD, deployment, incident investigation, documentation, release readiness |
| **Safe verification** | `forgecheck verify` plans by default and runs only with `--execute`; argv only, no shell; timeouts and output caps; deploy, publish, push and delete commands are refused |
| **Regression attribution** | `forgecheck verify --baseline HEAD` re-runs the tests on a snapshot of `HEAD` and separates new failures from pre-existing ones |
| **Evidence** | Versioned JSON schema, Markdown/text reports, secrets redacted before anything is written; agent statements kept in a separate "not verified" section |
| **Release verdict** | `READY` / `NOT_READY` / `INCONCLUSIVE`, computed only from recorded checks; requirements and blocking severity configurable in `forge.toml` |
| **CI integration** | A GitHub Action, JUnit XML, SARIF for code scanning, GitHub annotations, exit codes for any CI |
| **Review and security** | Heuristic diff review with `file:line` evidence and fixes; a secret scanner that never prints values |
| **Evaluations** | 21 scenarios on 20 practice repositories, 39 deterministic checks, a grader for recorded agent transcripts |
| **Benchmark** | 10 engineering tasks with hidden acceptance tests; run any agent with and without Forge and compare outcomes |

What it is **not**: an AI agent, a chatbot, a replacement for developers, a sandbox, or a complete
security audit. See [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md).

## Install

Python 3.11 or newer.

| Platform | Commands |
|---|---|
| Linux / macOS | `python3 -m venv .venv && . .venv/bin/activate && pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git` |
| Windows PowerShell | `py -3 -m venv .venv; .venv\Scripts\Activate.ps1; pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git` |
| From a clone | `git clone https://github.com/sajjadhaider1016-dot/project-forge.git; cd project-forge; pip install .` |

The command is `forgecheck`. `forge` and `project-forge` are kept as aliases for existing scripts,
but `forge` clashes with Foundry and ForgeCode, so the docs use `forgecheck` throughout. On PyPI
the package will be `forgecheck`.

Then check the install and give the skills to your agent:

```bash
forgecheck doctor                                  # Python, git, schemas, bundled skills
cd /path/to/your/project
forgecheck skills export --agent claude-code       # or codex, gemini-cli, cursor, github-copilot, windsurf
```

Details, uninstall and troubleshooting: [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Quick start

On your own repository:

```bash
forgecheck inspect .                                   # what is this project? (read-only)
forgecheck verify .                                    # what would run? (nothing executes)
forgecheck verify . --execute --baseline HEAD --evidence-out .forge-evidence/verify.json
forgecheck review . --evidence-out .forge-evidence/review.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck report .forge-evidence --release            # READY, NOT_READY or INCONCLUSIVE
```

Six steps on your own project: [docs/QUICKSTART.md](docs/QUICKSTART.md). A guided ten-minute walk-through with a practice repository: [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md).

## Ask questions about your code

Forge can answer questions about a repository with an AI provider you choose. It reads the
repository locally, picks the most relevant files for each question, redacts secrets, never
reads `.env` files or keys, and cites its answers as `path:line`.

```bash
pip install "forgecheck[chat]"        # adds the Anthropic SDK; OpenAI, Gemini and Ollama need nothing extra
set ANTHROPIC_API_KEY=...              # Windows (macOS/Linux: export ANTHROPIC_API_KEY=...)

forgecheck ask "where is the login handled?"          # one question about the current directory
forgecheck chat C:\path\to\my-project                 # opens a chat window in your browser
forgecheck ask --dry-run "how are payments retried?"  # show what would be sent, send nothing
```

| Provider | Set | Default model |
|---|---|---|
| Claude (Anthropic) | `ANTHROPIC_API_KEY`, or sign in with `ant auth login` and pass `--provider anthropic` | `claude-opus-5-5` |
| OpenAI | `OPENAI_API_KEY` and `--model` (or `FORGE_CHAT_MODEL`) | none, name one |
| Google Gemini | `GEMINI_API_KEY` | `gemini-flash-latest` |
| Local, offline (Ollama, LM Studio, any OpenAI-compatible server) | `--provider ollama --model NAME` (`--base-url` for other servers) | none, name one |

`forgecheck chat` opens a chat window served from your own computer (only this computer can
reach it); add `--terminal` to chat in the terminal instead.

Add `--evidence .forge-evidence` so answers can use what Forge actually ran and found (for
example "which tests failed and why?"). Details: [docs/CHAT.md](docs/CHAT.md).

## Demos

Seven end-to-end demonstrations with **actual recorded output**. Each is reproducible with one
command (`python examples/demos/run_demos.py N`) and CI re-runs all of them on every push.

| | Demo | What you see |
|---|---|---|
| 1 | [Systematic debugging](examples/demos/1-debugging/) | reproduce → root cause → one-line fix → regression test → `READY` |
| 2 | [New or pre-existing failure?](examples/demos/2-test-verification/) | `--baseline` names the one new failure and sets aside the old one |
| 3 | [Code review](examples/demos/3-code-review/) | disabled TLS, SQL built from an f-string, a left-over `breakpoint()`, each with `file:line` |
| 4 | [Secret in the logs](examples/demos/4-security-redaction/) | found, reported, and `[REDACTED]` everywhere |
| 5 | [Refusing false success](examples/demos/5-release-readiness/) | no tests → `INCONCLUSIVE`, even when the agent says "it works" |
| 6 | [Unfamiliar repository](examples/demos/6-discovery/) | `django/` and `react/` folders don't fool it: Flask, from the manifest, with evidence |
| 7 | ["All tests pass" (they don't)](examples/demos/7-false-success-claim/) | the agent skipped the failing test; `--baseline` refuses to call it fixed |

From demo 2, after a buggy change:

```text
$ forgecheck verify . --check test --execute --baseline HEAD
verify: unrelated-failure
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.065s; 1 passed, 2 failed, 0 errors, 0 skipped
  [FAIL] Regression check vs HEAD: python -m unittest discover -s tests — 1 new failure(s) not present in the baseline: test_pricing.PricingTest.test_discount_over_100; pre-existing: test_mailer.MailerTest.test_subject_contains_order_id
overall: [FAIL]
```

## Use it in CI

The repository is also a GitHub Action. On a pull request it runs the discovered checks (with
`baseline: "true"` it also tells new failures from old ones), scans for secrets, reviews the diff,
writes a job summary, annotations, JUnit XML and SARIF, and fails only on `NOT_READY` by default:

```yaml
- uses: sajjadhaider1016-dot/project-forge@<COMMIT-SHA>   # pin a reviewed commit
  with:
    checks: test,lint
    baseline: "true"
```

Without the action, any CI can call the CLI and use its exit codes:

```bash
forgecheck report evidence --release --format junit --out forge-junit.xml   # test view in CI
forgecheck report evidence --format sarif --out forge.sarif                 # code scanning
forgecheck report evidence --release --format github                        # PR annotations
```

Ready-to-copy workflows for GitHub (including SARIF upload) and GitLab: [examples/ci/](examples/ci/).
Guide: [docs/CI-INTEGRATION.md](docs/CI-INTEGRATION.md).

## Benchmark: does it help agents?

Skill collections often claim to make agents better without measuring it. `forgecheck bench` measures
outcomes: each task is a small repository with **hidden acceptance tests** that are copied in only
after the agent finishes. A run passes only if those tests pass **and** the files the task
protects (usually the existing tests) are unchanged.

```bash
forgecheck bench list          # 10 tasks: bug fix, feature, regression, test writing, security, ...
forgecheck bench selftest      # proves each task is valid: the start fails, the reference solution passes
forgecheck bench run bug-fix-discount --agent my-agent --repeat 5 --execute --results-dir results \
    --agent-cmd -- my-agent-cli {prompt}
forgecheck bench run bug-fix-discount --agent my-agent --repeat 5 --execute --results-dir results \
    --with-forge claude-code --agent-cmd -- my-agent-cli {prompt}
forgecheck bench summarize results   # pass rate per condition, shown only with 3+ runs
```

**No real-agent results are published yet.** Running agents costs API credits, so none have been
run; the harness, methodology and manual-run process are ready: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## CLI

| Command | Purpose |
|---|---|
| `forgecheck doctor` | Check Python, git, schemas, bundled skills, toolchains |
| `forgecheck inspect [PATH]` | Languages, frameworks (only with manifest evidence), commands, git state, entry points |
| `forgecheck verify [PATH] [--execute] [--baseline REF]` | Plan or run test/build/lint/typecheck; attribute failures |
| `forgecheck compare BASE CURRENT` | New versus pre-existing failures from two evidence files |
| `forgecheck diff`, `forgecheck review` | Change summary; heuristic review with evidence and remediation |
| `forgecheck scan secrets`, `forgecheck redact` | Find secrets without printing them; redact files or stdin |
| `forgecheck tests collect` | Normalise JUnit XML, TAP and runner summaries |
| `forgecheck probe http`, `dns`, `tls` | Post-deployment checks against targets you name |
| `forgecheck note`, `forgecheck report` | Record labelled agent statements; render reports (Markdown, text, JSON, JUnit, SARIF, GitHub annotations) and the release verdict |
| `forgecheck skills list`, `validate`, `export` | Validate skills (with injection lint) and install them for an agent |
| `forgecheck ask`, `forgecheck chat` | Answer questions about your code with the AI provider you choose |
| `forgecheck demo list`, `create` | Create practice repositories |
| `forgecheck eval list`, `validate`, `run`, `grade` | Run evaluation scenarios; grade agent transcripts |
| `forgecheck bench list`, `selftest`, `run`, `prepare`, `grade`, `summarize` | Outcome benchmark for agents, with and without Forge |

Every command supports `--json`. Exit codes: `0` PASS, `1` FAIL, `2` usage, `3` ERROR,
`4` INCONCLUSIVE/NOT_RUN, `5` blocked by policy. Full reference: [docs/CLI-REFERENCE.md](docs/CLI-REFERENCE.md).

## Configuration

Optional. Put a `forge.toml` in the project (or `[tool.forge]` in `pyproject.toml`):

```toml
[release]
require = ["test", "lint", "secrets", "review"]   # what must be PASS for READY
block_on = "high"                                 # findings at this severity or worse block

[verify]
checks = ["test", "lint"]                         # what `forgecheck verify` runs by default
```

Configuration can only choose among built-in behaviour; it can never add a command to run. The
effective policy and where it came from are printed in every release report, so a weakened gate is
visible. Reference: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Supported ecosystems

Forge discovers checks from each ecosystem's own conventions and says so when it cannot.

| Ecosystem | Test | Build | Lint / typecheck |
|---|---|---|---|
| Python | pytest, unittest | `compileall` (syntax only) | ruff, mypy (when configured) |
| JavaScript / TypeScript (React, Next.js, Vue, Angular, ...) | npm / pnpm / yarn / bun scripts | scripts | scripts, `tsc --noEmit` |
| Go | `go test ./...` | `go build ./...` | `go vet ./...` |
| Rust | `cargo test` | `cargo build` | `cargo clippy` |
| Java / Kotlin | Maven, Gradle (wrappers preferred) | | |
| C# / .NET | `dotnet test` | `dotnet build` | |
| C / C++ | `ctest` (configured CMake builds), `make test` | `cmake --build`, `make build` | |
| Ruby | RSpec, minitest via rake | | |
| PHP | PHPUnit, `composer test` | | |
| Swift | `swift test` | `swift build` | |
| Dart / Flutter | `dart test`, `flutter test` | | `dart analyze`, `flutter analyze` |
| Terraform, Helm | | | `terraform fmt -check`, `helm lint` |

Command discovery for every row is covered by unit tests; only Python commands are executed end to
end in Forge's own CI. Details: [docs/ECOSYSTEMS.md](docs/ECOSYSTEMS.md).

## Skills

How the fifteen skills cover the twelve core engineering areas, their helper scripts and how to use
them without the CLI: [docs/SKILLS.md](docs/SKILLS.md).

| Skill | Use it to |
|---|---|
| [`project-discovery`](skills/project-discovery/SKILL.md) | Map an unfamiliar repository with evidence for every claim |
| [`requirements-engineering`](skills/requirements-engineering/SKILL.md) | Turn a vague request into testable requirements |
| [`architecture-decisions`](skills/architecture-decisions/SKILL.md) | Compare real options against explicit criteria and record an ADR |
| [`implementation-planning`](skills/implementation-planning/SKILL.md) | Write small ordered plans naming files, tests and verification commands |
| [`software-development`](skills/software-development/SKILL.md) | Change code in the project's own style without touching user work |
| [`systematic-debugging`](skills/systematic-debugging/SKILL.md) | Reproduce → hypotheses → root cause → minimal fix → regression test |
| [`test-engineering`](skills/test-engineering/SKILL.md) | Discover the real test tooling first, then write tests |
| [`code-review`](skills/code-review/SKILL.md) | Report findings with severity, `file:line`, evidence and remediation |
| [`security-engineering`](skills/security-engineering/SKILL.md) | Defensive review: secrets, auth, injection, dependencies, configuration |
| [`dependency-review`](skills/dependency-review/SKILL.md) | Lockfiles, unpinned and git dependencies, install hooks, committed secrets files |
| [`ci-cd-engineering`](skills/ci-cd-engineering/SKILL.md) | Inspect and fix pipelines across CI providers |
| [`deployment-engineering`](skills/deployment-engineering/SKILL.md) | Prepare and verify deployments; never deploy unasked |
| [`incident-investigation`](skills/incident-investigation/SKILL.md) | Timeline from logs and changes, trigger versus root cause, blameless report |
| [`documentation-engineering`](skills/documentation-engineering/SKILL.md) | Check docs against the real commands and interfaces |
| [`release-readiness`](skills/release-readiness/SKILL.md) | Give an evidence-based READY / NOT_READY / INCONCLUSIVE verdict |

Each `SKILL.md` is short and loads detail from `references/` only when needed. To add one, see
[docs/SKILL-CONTRIBUTION-GUIDE.md](docs/SKILL-CONTRIBUTION-GUIDE.md).

## Supported agents

`forgecheck skills export --agent <agent>` copies validated skills to the directory each vendor
documents. The ecosystem installer should also work (`npx skills add sajjadhaider1016-dot/project-forge`, untested).

| Agent | Project directory | Status |
|---|---|---|
| Claude Code | `.claude/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| OpenAI Codex | `.agents/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| Gemini CLI | `.gemini/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| Cursor | `.cursor/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| GitHub Copilot | `.github/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| Windsurf / Devin Desktop | `.windsurf/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| Continue and other clients | `.agents/skills/` via `--agent universal` | Unverified: depends on the client reading `.agents/skills` |

Sources and differences: [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

## How it works

```text
 your agent ──reads──▶ skills/<name>/SKILL.md   (procedure: what to check, what never to do)
     │
     └──runs──▶ forgecheck inspect / verify / review / scan / probe
                   │  execution policy · timeouts · redaction
                   ▼
              evidence JSON (schema 1.0) ──▶ forgecheck report ──▶ Markdown + release verdict
                                                   ▲
                       forgecheck note (agent claims: kept separate, never affect the verdict)
```

Which stages a task needs, from a docs fix to a release: [docs/WORKFLOW.md](docs/WORKFLOW.md).
Evidence fields: [docs/EVIDENCE-SCHEMA.md](docs/EVIDENCE-SCHEMA.md).
Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). What counts as verified:
[docs/VERIFICATION-METHODOLOGY.md](docs/VERIFICATION-METHODOLOGY.md).

## Security

- **Read-only by default.** Nothing executes without `--execute`; repository-defined scripts
  (npm scripts, Makefile targets) also need `--allow-repo-scripts`.
- **Refused commands.** Deleting, privilege escalation, publishing, `git push`/`commit`/`reset`,
  `kubectl apply`, `terraform apply`, cloud CLIs, network tools and inline shell code. Installers
  need `--allow-install`.
- **No secrets in output.** Redaction runs before anything is printed or written.
- **No network** except `forgecheck probe` against hosts you name. No telemetry.
- **Not a sandbox.** `--execute` runs the project's tests with your privileges.

What is guaranteed and what is not: [docs/SECURITY-GUARANTEES.md](docs/SECURITY-GUARANTEES.md),
[threat model](docs/THREAT-MODEL.md). Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## Tested, supported, experimental

| Area | Status | Evidence |
|---|---|---|
| CLI on Linux, Windows, macOS (Python 3.11–3.14) | **Tested** in CI | [tests workflow](.github/workflows/tests.yml) |
| CLI on a real Windows 11 PC (Python 3.14) | **Tested** once, 2026-12-19 | [implementation report](docs/IMPLEMENTATION-REPORT.md) |
| Clean wheel install | **Tested** in CI | `clean-install` job |
| Skill validity, evaluation scenarios, demos | **Tested** in CI | skills and documentation workflows |
| Skills export layout for 6 agents | **Tested** | `tests/test_skills.py` |
| GitHub Action (READY and NOT_READY paths) | **Tested** locally; CI job on Linux and Windows | [action workflow](.github/workflows/action.yml) |
| Benchmark tasks are valid (start fails, reference passes) | **Tested** in CI | `forgecheck bench selftest` |
| Command discovery for 12 ecosystems | **Tested** (discovery only) | `tests/test_ecosystems.py` |
| Skills improving real agent behaviour | **Not yet measured** | [docs/BENCHMARKS.md](docs/BENCHMARKS.md) |
| `npx skills add` installation | **Untested** | |
| PyPI package | **Planned** | [ROADMAP.md](ROADMAP.md) |

## How Forge compares

Other projects publish excellent agent skills: [obra/superpowers](https://github.com/obra/superpowers),
[addyosmani/agent-skills](https://github.com/addyosmani/agent-skills),
[OpenSelfHosting/skills](https://github.com/OpenSelfHosting/skills) (which also puts evidence first)
and [petrkindlmann/qa-skills](https://github.com/petrkindlmann/qa-skills). Forge's focus is the
executable side: a verification CLI whose output is schema-validated evidence, regression
attribution, an enforced execution policy, and a release verdict agents cannot talk their way into.
Sourced comparison: [docs/COMPETITIVE-ANALYSIS.md](docs/COMPETITIVE-ANALYSIS.md).

## Contributing

Good first contributions: a review rule, a test-output parser for another runner, an evaluation
scenario, or a recorded transcript of a real agent run. Start with
[CONTRIBUTING.md](CONTRIBUTING.md) and the [contributor roadmap](docs/CONTRIBUTOR-ROADMAP.md).
Questions go to [SUPPORT.md](SUPPORT.md). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

Tutorials for common tasks are in [docs/tutorials](docs/tutorials/README.md); a static project
page lives in [`site/`](site/index.html).

## Roadmap

Next: published real-agent benchmark results, a PyPI release as `forgecheck` (see
[docs/NAME-EVALUATION.md](docs/NAME-EVALUATION.md)) and native
plugin packaging. Full list: [ROADMAP.md](ROADMAP.md).

## Founder and maintainer

**Sajjad Haider** — Founder, Creator & Developer of Project Forge | AI & Software Developer

Project Forge was created and founded by Sajjad Haider
([@sajjadhaider1016-dot](https://github.com/sajjadhaider1016-dot)), who leads its development,
owns the repository and maintains it. He sets the product direction: an engineering control system
that makes AI-generated work verifiable instead of taken on trust.

Contributions are welcome and credited in the [changelog](CHANGELOG.md) and the GitHub
contributor list. See [MAINTAINERS.md](MAINTAINERS.md) for how decisions are made.

## License

[Apache License 2.0](LICENSE). Copyright 2026 Sajjad Haider.
