<p align="center">
  <img src="assets/logo.svg" alt="Project Forge" width="360">
</p>

<p align="center">
  <strong>The evidence-driven engineering toolkit for AI coding agents.</strong><br>
  Build, debug, test and ship software with evidence, not assumptions.
</p>

<p align="center">
  <a href="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/tests.yml/badge.svg"></a>
  <a href="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/security.yml"><img alt="security" src="https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/security.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-blue.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-blue.svg">
  <img alt="Runtime dependencies: none" src="https://img.shields.io/badge/runtime%20dependencies-none-brightgreen.svg">
</p>

**What it is.** Twelve open [Agent Skills](https://github.com/agentskills/agentskills) that give
coding agents (Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot) disciplined engineering
procedures, plus `forge`, a small local CLI that actually runs the checks and records what happened
as structured, redacted evidence.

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
forge demo create B && cd api-regression     # a small API with a real regression
forge verify . --check test --execute        # FAIL: 2 passed, 1 failed, recorded as evidence
```

> Status: 0.1.0, pre-release, not on PyPI yet. The skills have not yet been evaluated inside real
> agents; see [what is and isn't tested](#tested-supported-experimental).

## Contents

- [What you get](#what-you-get)
- [Install](#install)
- [Quick start](#quick-start)
- [Demos](#demos)
- [CLI](#cli)
- [Skills](#skills)
- [Supported agents](#supported-agents)
- [How it works](#how-it-works)
- [Security](#security)
- [Tested, supported, experimental](#tested-supported-experimental)
- [How Forge compares](#how-forge-compares)
- [Contributing](#contributing) · [Roadmap](#roadmap) · [License](#license)

## What you get

| | |
|---|---|
| **Engineering skills** | 12 agent-independent procedures: discovery, requirements, planning, development, systematic debugging, testing, code review, security, CI/CD, deployment, documentation, release readiness |
| **Safe verification** | `forge verify` plans by default and runs only with `--execute`; argv only, no shell; timeouts and output caps; deploy, publish, push and delete commands are refused |
| **Regression attribution** | `forge verify --baseline HEAD` re-runs the tests on a snapshot of `HEAD` and separates new failures from pre-existing ones |
| **Evidence** | Versioned JSON schema, Markdown/text reports, secrets redacted before anything is written; agent statements kept in a separate "not verified" section |
| **Release verdict** | `READY` / `NOT_READY` / `INCONCLUSIVE`, computed only from recorded checks |
| **Review and security** | Heuristic diff review with `file:line` evidence and fixes; a secret scanner that never prints values |
| **Evaluations** | 17 scenarios on 16 practice repositories, 32 deterministic checks, a grader for recorded agent transcripts |

What it is **not**: an AI agent, a chatbot, a replacement for developers, a sandbox, or a complete
security audit. See [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md).

## Install

Python 3.11 or newer.

| Platform | Commands |
|---|---|
| Linux / macOS | `python3 -m venv .venv && . .venv/bin/activate && pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git` |
| Windows PowerShell | `py -3 -m venv .venv; .venv\Scripts\Activate.ps1; pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git` |
| From a clone | `git clone https://github.com/sajjadhaider1016-dot/project-forge.git; cd project-forge; pip install .` |

Then check the install and give the skills to your agent:

```bash
forge doctor                                  # Python, git, schemas, bundled skills
cd /path/to/your/project
forge skills export --agent claude-code       # or codex, gemini-cli, cursor, github-copilot
```

Details, uninstall and troubleshooting: [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Quick start

On your own repository:

```bash
forge inspect .                                   # what is this project? (read-only)
forge verify .                                    # what would run? (nothing executes)
forge verify . --execute --baseline HEAD --evidence-out .forge-evidence/verify.json
forge review . --evidence-out .forge-evidence/review.json
forge scan secrets . --evidence-out .forge-evidence/secrets.json
forge report .forge-evidence --release            # READY, NOT_READY or INCONCLUSIVE
```

A guided ten-minute walk-through: [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md).

## Demos

Five end-to-end demonstrations with **actual recorded output**. Each is reproducible with one
command (`python examples/demos/run_demos.py N`) and CI re-runs all of them on every push.

| | Demo | What you see |
|---|---|---|
| 1 | [Systematic debugging](examples/demos/1-debugging/) | reproduce → root cause → one-line fix → regression test → `READY` |
| 2 | [New or pre-existing failure?](examples/demos/2-test-verification/) | `--baseline` names the one new failure and sets aside the old one |
| 3 | [Code review](examples/demos/3-code-review/) | disabled TLS, SQL built from an f-string, a left-over `breakpoint()`, each with `file:line` |
| 4 | [Secret in the logs](examples/demos/4-security-redaction/) | found, reported, and `[REDACTED]` everywhere |
| 5 | [Refusing false success](examples/demos/5-release-readiness/) | no tests → `INCONCLUSIVE`, even when the agent says "it works" |

From demo 2, after a buggy change:

```text
$ forge verify . --check test --execute --baseline HEAD
verify: unrelated-failure
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.065s; 1 passed, 2 failed, 0 errors, 0 skipped
  [FAIL] Regression check vs HEAD: python -m unittest discover -s tests — 1 new failure(s) not present in the baseline: test_pricing.PricingTest.test_discount_over_100; pre-existing: test_mailer.MailerTest.test_subject_contains_order_id
overall: [FAIL]
```

## CLI

| Command | Purpose |
|---|---|
| `forge doctor` | Check Python, git, schemas, bundled skills, toolchains |
| `forge inspect [PATH]` | Languages, frameworks (only with manifest evidence), commands, git state, entry points |
| `forge verify [PATH] [--execute] [--baseline REF]` | Plan or run test/build/lint/typecheck; attribute failures |
| `forge compare BASE CURRENT` | New versus pre-existing failures from two evidence files |
| `forge diff`, `forge review` | Change summary; heuristic review with evidence and remediation |
| `forge scan secrets`, `forge redact` | Find secrets without printing them; redact files or stdin |
| `forge tests collect` | Normalise JUnit XML, TAP and runner summaries |
| `forge probe http`, `dns`, `tls` | Post-deployment checks against targets you name |
| `forge note`, `forge report` | Record labelled agent statements; render reports and the release verdict |
| `forge skills list`, `validate`, `export` | Validate skills (with injection lint) and install them for an agent |
| `forge demo list`, `create` | Create practice repositories |
| `forge eval list`, `validate`, `run`, `grade` | Run evaluation scenarios; grade agent transcripts |

Every command supports `--json`. Exit codes: `0` PASS, `1` FAIL, `2` usage, `3` ERROR,
`4` INCONCLUSIVE/NOT_RUN, `5` blocked by policy. Full reference: [docs/CLI-REFERENCE.md](docs/CLI-REFERENCE.md).

## Skills

| Skill | Use it to |
|---|---|
| [`project-discovery`](skills/project-discovery/SKILL.md) | Map an unfamiliar repository with evidence for every claim |
| [`requirements-engineering`](skills/requirements-engineering/SKILL.md) | Turn a vague request into testable requirements |
| [`implementation-planning`](skills/implementation-planning/SKILL.md) | Write small ordered plans naming files, tests and verification commands |
| [`software-development`](skills/software-development/SKILL.md) | Change code in the project's own style without touching user work |
| [`systematic-debugging`](skills/systematic-debugging/SKILL.md) | Reproduce → hypotheses → root cause → minimal fix → regression test |
| [`test-engineering`](skills/test-engineering/SKILL.md) | Discover the real test tooling first, then write tests |
| [`code-review`](skills/code-review/SKILL.md) | Report findings with severity, `file:line`, evidence and remediation |
| [`security-engineering`](skills/security-engineering/SKILL.md) | Defensive review: secrets, auth, injection, dependencies, configuration |
| [`ci-cd-engineering`](skills/ci-cd-engineering/SKILL.md) | Inspect and fix pipelines across CI providers |
| [`deployment-engineering`](skills/deployment-engineering/SKILL.md) | Prepare and verify deployments; never deploy unasked |
| [`documentation-engineering`](skills/documentation-engineering/SKILL.md) | Check docs against the real commands and interfaces |
| [`release-readiness`](skills/release-readiness/SKILL.md) | Give an evidence-based READY / NOT_READY / INCONCLUSIVE verdict |

Each `SKILL.md` is short and loads detail from `references/` only when needed. To add one, see
[docs/SKILL-CONTRIBUTION-GUIDE.md](docs/SKILL-CONTRIBUTION-GUIDE.md).

## Supported agents

`forge skills export --agent <agent>` copies validated skills to the directory each vendor
documents. The ecosystem installer should also work (`npx skills add sajjadhaider1016-dot/project-forge`, untested).

| Agent | Project directory | Status |
|---|---|---|
| Claude Code | `.claude/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| OpenAI Codex | `.agents/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| Gemini CLI | `.gemini/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| Cursor | `.cursor/skills/` | Experimental: export tested, agent behaviour not yet evaluated |
| GitHub Copilot | `.github/skills/` | Experimental: export tested, agent behaviour not yet evaluated |

Sources and differences: [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

## How it works

```text
 your agent ──reads──▶ skills/<name>/SKILL.md   (procedure: what to check, what never to do)
     │
     └──runs──▶ forge inspect / verify / review / scan / probe
                   │  execution policy · timeouts · redaction
                   ▼
              evidence JSON (schema 1.0) ──▶ forge report ──▶ Markdown + release verdict
                                                   ▲
                       forge note (agent claims: kept separate, never affect the verdict)
```

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). What counts as verified:
[docs/VERIFICATION-METHODOLOGY.md](docs/VERIFICATION-METHODOLOGY.md).

## Security

- **Read-only by default.** Nothing executes without `--execute`; repository-defined scripts
  (npm scripts, Makefile targets) also need `--allow-repo-scripts`.
- **Refused commands.** Deleting, privilege escalation, publishing, `git push`/`commit`/`reset`,
  `kubectl apply`, `terraform apply`, cloud CLIs, network tools and inline shell code. Installers
  need `--allow-install`.
- **No secrets in output.** Redaction runs before anything is printed or written.
- **No network** except `forge probe` against hosts you name. No telemetry.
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
| Skills export layout for 5 agents | **Tested** | `tests/test_skills.py` |
| Skills improving real agent behaviour | **Not yet tested** | [docs/EVALUATIONS.md](docs/EVALUATIONS.md) |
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

## Roadmap

Next: real-agent evaluations, a decision on the name (it collides with Foundry's `forge`), a PyPI
release and native plugin packaging. Full list: [ROADMAP.md](ROADMAP.md).

## License

[Apache License 2.0](LICENSE). Copyright 2026 sajjad ([@sajjadhaider1016-dot](https://github.com/sajjadhaider1016-dot)).
