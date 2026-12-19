# Project Forge

[![ci](https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/sajjadhaider1016-dot/project-forge/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![Runtime dependencies: none](https://img.shields.io/badge/runtime%20dependencies-none-brightgreen.svg)

**The evidence-driven engineering toolkit for AI coding agents.**

Forge gives AI coding agents (and the people supervising them) two things:

1. **Twelve engineering skills** in the open [Agent Skills](https://github.com/agentskills/agentskills)
   format: project discovery, requirements, planning, development, debugging, testing,
   code review, security, CI/CD, deployment, documentation and release readiness.
2. **A local, deterministic CLI (`forge`)** that inspects repositories, runs checks under an
   explicit execution policy, and writes **structured evidence** that separates what was
   actually verified from what an agent merely said.

Status: **0.1.0, pre-release.** Not yet published to PyPI or any skills registry.

---

## The problem

Coding agents routinely report "all tests pass" or "deployed successfully" without having run
anything, run the wrong command, or count skipped and unexecuted checks as success. Reviewers then
have to reconstruct what really happened from a chat log.

Forge's rule is **no unverified success claims**:

- every check ends in one of five states, `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_RUN` or `ERROR`,
  never a blended score;
- a check that was not executed is `NOT_RUN`, and a test run that collected zero tests is
  `INCONCLUSIVE`; neither counts as passing;
- statements an agent records (`forge note`) are rendered in a separate section labelled
  *not verified by Forge*, and cannot change a release verdict.

## What Forge actually does

| Area | What exists today |
|---|---|
| Repository inspection | Languages, frameworks **only from manifests/config with the evidence line**, manifests, instruction files (AGENTS.md, CLAUDE.md, …), CI providers, entry points, git state including uncommitted changes |
| Command discovery | Test/build/lint/typecheck commands for Python, Node (npm/pnpm/yarn), Go, Rust, Maven, Gradle, .NET, Ruby, PHP, Make; each labelled by provenance (tool convention vs. repository-defined script) |
| Safe execution | `forge verify` is a **dry run unless `--execute`**; argv lists only (no shell); timeouts with process-tree kill; output caps; deny policy for destructive, publishing, deployment and infrastructure commands (exit 5) |
| Evidence | Versioned JSON schema (`forge.evidence` 1.0), redaction of secrets before anything is written, Markdown/text/JSON reports, release verdict `READY` / `NOT_READY` / `INCONCLUSIVE` |
| Review & security | Heuristic diff review (SQL building, disabled TLS, `shell=True`, unsafe YAML, deleted tests, unpinned GitHub Actions, …) and a pattern-based secret scanner that never prints values |
| Probes | HTTP status/body checks, DNS resolution and TLS certificate checks, only against targets you name |
| Skills tooling | Spec + stricter Forge validation with prompt-injection lint; export into documented discovery directories of five agents |
| Evaluations | 17 scenarios over 16 fixture repositories; 32 deterministic checks; a transcript grader for recorded agent runs |

The runtime has **no third-party dependencies** (Python standard library only), needs no network,
no API key and no Docker.

## How Forge differs (and where it does not)

Several projects already publish engineering skills for agents; see
[docs/COMPETITIVE-ANALYSIS.md](docs/COMPETITIVE-ANALYSIS.md) for sources. Some of them, notably
OpenSelfHosting/skills, already emphasise evidence over confidence, and petrkindlmann/qa-skills
ships a QA runner with JSON evidence. Forge's specific bet is the combination of:

- an executable CLI whose output is a schema-validated evidence record, not prose;
- a fixed five-state vocabulary shared by the skills, the CLI and the reports;
- a release verdict computed only from tool-recorded evidence;
- an execution policy enforced in code, with adversarial tests;
- deterministic evaluation fixtures plus a transcript grader with stated limitations.

Forge deliberately does **not** reimplement a skills registry or installer for 70+ agents
(use the [`skills` CLI](https://github.com/vercel-labs/skills) for that), a sandbox, or a SAST/SCA scanner.

## Installation

Requires Python 3.11 or newer. Full details, including PowerShell, are in
[docs/INSTALLATION.md](docs/INSTALLATION.md).

```bash
git clone https://github.com/sajjadhaider1016-dot/project-forge.git
cd project-forge
python -m venv .venv
. .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
forge doctor
```

Then make the skills visible to your agent, e.g. for a project used with Codex or Claude Code:

```bash
cd /path/to/your/project
forge skills export --agent codex --dry-run      # shows what would be written
forge skills export --agent codex,claude-code
```

## A real example

The following was produced by the commands shown, on a copy of the `api-regression` evaluation
fixture after fixing its bug (a missing user returned 500 instead of 404). The output is
unedited apart from the shell prompt; the full set is in
[docs/examples/end-to-end/](docs/examples/end-to-end/).

```text
$ forge verify . --check test --check build --execute --evidence-out .forge-evidence/verify.json
running: python -m unittest discover -s tests
running: python -m compileall -q src
verify: app
  [PASS] test: python -m unittest discover -s tests — exit 0 in 0.064s; 3 passed, 0 failed, 0 errors, 0 skipped
  [PASS] build: python -m compileall -q src — exit 0 in 0.033s
overall: [PASS]
evidence written: .forge-evidence/verify.json

$ forge review . --evidence-out .forge-evidence/review.json
review vs HEAD: 1 file(s), +4 -6, 1 finding(s)
    MEDIUM Code changed without test changes  [(change set)]
           evidence: src/userapi/app.py
           fix: Add or update tests covering the change, or state why existing tests cover it.
overall: [PASS]

$ forge note .forge-evidence/review.json --source agent --basis hypothesis --text "No caller relies on the old 500 response."
recorded agent hypothesis: No caller relies on the old 500 response.
note: this statement is shown as unverified in reports unless forge itself checked it

$ forge report .forge-evidence --release --format text
...
RELEASE VERDICT: READY
```

Before the fix, the same `verify` reported `[FAIL] ... 2 passed, 1 failed` and exited 1. Without
`--execute` it reports `[NOT_RUN] ... planned only` and exits 4: planning is never success.

The Markdown report ([report.md](docs/examples/end-to-end/report.md)) lists the agent's hypothesis
under **"Agent- and user-reported statements (not verified by Forge)"**.

## CLI at a glance

```text
forge version | doctor
forge inspect [PATH]
forge verify [PATH] [--check test|build|lint|typecheck]... [--execute] [--allow-repo-scripts]
forge verify [PATH] --execute --cmd -- PROGRAM ARGS...
forge diff | review [PATH] [--base REF] [--staged]
forge scan secrets [PATH]        forge redact [FILE]        forge tests collect FILE...
forge probe http URL | dns HOST | tls HOST[:PORT]
forge validate FILE [--kind evidence|scenario|transcript|skill]
forge note EVIDENCE --basis BASIS --text TEXT [--source agent|user]
forge report EVIDENCE... [--format md|text|json] [--release] [--out FILE]
forge skills list | validate [--strict] | export --agent AGENT[,AGENT]
forge eval list | validate | run | grade --transcript FILE
```

Every command accepts `--json`. Exit codes: `0` OK/PASS, `1` FAIL, `2` usage error, `3` ERROR,
`4` INCONCLUSIVE/NOT_RUN, `5` blocked by policy. Full reference: [docs/CLI-REFERENCE.md](docs/CLI-REFERENCE.md).

## Skills catalogue

| Skill | Use it to | Script |
|---|---|---|
| `project-discovery` | Map an unfamiliar repository with evidence for every claim | `repo_snapshot.py` |
| `requirements-engineering` | Turn a vague request into testable requirements and acceptance criteria | template |
| `implementation-planning` | Produce a small ordered plan naming files, tests and verification commands | template |
| `software-development` | Implement a change following existing conventions, preserving user changes | – |
| `systematic-debugging` | Reproduce → baseline → competing hypotheses → smallest fix → regression test | `repro.py` |
| `test-engineering` | Discover the project's real test tooling, then design and write tests | `inventory_tests.py` |
| `code-review` | Findings with severity, file:line, evidence and remediation | – |
| `security-engineering` | Defensive review: secrets, authn/z, injection, dependencies, configuration | `secret_scan.py` |
| `ci-cd-engineering` | Inspect and repair pipelines across CI providers | `ci_inventory.py` |
| `deployment-engineering` | Prepare and verify deployments; never deploy unasked | `healthcheck.py` |
| `documentation-engineering` | Check docs against the real commands and interfaces | `check_docs.py` |
| `release-readiness` | Risk-based READY / NOT_READY / INCONCLUSIVE verdict from evidence | template |

Each skill keeps `SKILL.md` short and puts detail in `references/`. Writing your own:
[docs/SKILL-AUTHORING.md](docs/SKILL-AUTHORING.md).

## Supported agents

`forge skills export` writes to the directories each vendor documents. **No agent has yet been
tested end-to-end** (agent discovers and follows a Forge skill); only the exported layout is
tested. Details and sources: [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

| Agent | Project directory | User directory |
|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| OpenAI Codex | `.agents/skills/` | `~/.agents/skills/` |
| Gemini CLI | `.gemini/skills/` | `~/.gemini/skills/` |
| Cursor | `.cursor/skills/` | `~/.cursor/skills/` |
| GitHub Copilot | `.github/skills/` | `~/.copilot/skills/` |

## Security model

Read-only by default; nothing executes without `--execute`; repository-defined scripts need
`--allow-repo-scripts`; dependency installation needs `--allow-install`; publishing, pushing,
deployment and infrastructure commands are always refused by the CLI (the person runs those
themselves); secrets are redacted before anything is
printed or written; no network access except probes against targets you name. Running a test
suite still runs repository code with your privileges: Forge is **not a sandbox**.
See [SECURITY.md](SECURITY.md), [docs/SECURITY-MODEL.md](docs/SECURITY-MODEL.md) and
[docs/THREAT-MODEL.md](docs/THREAT-MODEL.md).

## Testing and evaluation

- `pytest`: unit, integration, CLI end-to-end and adversarial security tests (`tests/`).
- `ruff` lint and format checks, `mypy --strict` on `src/forge`.
- `forge skills validate --strict` on the bundled skills.
- `forge eval run`: deterministic checks of Forge's tools against fixture repositories.
- `forge eval grade`: rubric grading of a recorded agent transcript.

Deterministic checks show that Forge's **tools** behave correctly on the fixtures. They do **not**
show that any AI agent follows the skills. The bundled transcripts are hand-written examples for
testing the grader, not agent output. See [docs/EVALUATIONS.md](docs/EVALUATIONS.md).

## Limitations

- Not tested inside a real agent yet; not tested on real Windows or macOS hardware yet (CI is
  configured for both but has not run, because the repository has not been pushed).
- Framework detection, review rules and secret detection are heuristics and miss things.
- `compileall` as a "build" check only proves Python syntax.
- The name `forge` collides with other tools (Foundry's `forge`, ForgeCode's `.forge/`); the
  package also installs `project-forge` as an alias. See [docs/ROADMAP.md](docs/ROADMAP.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
Licensed under the [Apache License 2.0](LICENSE).
