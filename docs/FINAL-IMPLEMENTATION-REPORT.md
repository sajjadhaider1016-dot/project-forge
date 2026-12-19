# Final Implementation Report: Project Forge 0.2.0

Date: 2026-12-19. Project Forge was created and founded by **Sajjad Haider**, who owns the
repository and leads development. Engineering work in this round was done under his direction
with AI-assisted development tools; no AI tool is credited as founder, author or maintainer.

## 1. Product summary

Project Forge is an engineering control system for AI coding agents. It has two halves that work
together:

- **A local CLI (`forge`).** It maps a repository, discovers and runs the project's own checks
  under a strict execution policy, and reviews changes. It records everything as
  schema-validated, redacted evidence and turns that evidence into reports and a release verdict.
- **Fifteen Agent Skills.** These are procedures in the open SKILL.md format. They tell an agent
  how to do the work and to prove it with the CLI.

The point is accountability. An agent's "all tests pass" is recorded as a claim, and Forge's own
result is recorded as a fact. The two are never merged, and "not run" never becomes "passed".

## 2. Implemented functionality

| Area | What works | Tested by |
|---|---|---|
| Project intelligence | Languages, frameworks (manifest evidence only), manifests, entry points, components, CI, containers, env templates (names only), real `.env` files, instruction files, git state | `tests/test_inspect.py`, `tests/test_ecosystems.py`, scenario K |
| Command discovery | Test, build, lint and typecheck by default for 13 ecosystems; opt-in format, audit and package; provenance on every command (`tool-convention` or `repository-script`) | `tests/test_ecosystems.py` |
| Verification | Dry run by default; `--execute`; `--cmd` for one exact command; timeouts with process-tree kill; output caps; deny policy; parsed test counts; zero tests means `INCONCLUSIVE`; `--baseline REF` separates new failures from old ones | `tests/test_runner.py`, `tests/test_cli.py`, `tests/test_baseline.py`, demos 1, 2 and 5 |
| Evidence | `forge.evidence` 1.0: ids, timestamps, project identity, commands, checks, tests, findings, claims split by source (forge, agent, user) and basis, limitations, redaction count; atomic writes | `tests/test_schema.py`, [EVIDENCE-SCHEMA.md](EVIDENCE-SCHEMA.md) |
| Review | 30 rules covering correctness, security, testing, CI, deployment and dependencies, plus deleted tests and removed assertions. Each finding has severity, file and line, redacted evidence, detail with impact, remediation and confidence | `tests/test_diff_review.py`, scenario N, demo 3 |
| Secrets | 18 credential patterns (keys, tokens, private keys, JWTs, URL credentials) plus key/value assignments; values are never printed or stored | `tests/test_redaction.py`, `tests/security/`, demo 4 |
| Deployment verification | HTTP status, body text, expected headers, final URL after redirects, DNS, TLS expiry and validity | `tests/test_probes.py`, scenario E |
| Release readiness | READY, NOT_READY or INCONCLUSIVE from 14 requirement types, including `git-clean`. The blocking severity is configurable, and every blocker and gap is listed | `tests/test_report.py`, scenarios J and Q, demo 5 |
| Reports | Text, Markdown, JSON, JUnit, SARIF, GitHub annotations; deterministic | `tests/test_report.py`, `tests/test_ci_formats.py` |
| CI | Composite GitHub Action; example workflows for GitHub and GitLab | Local simulation; `.github/workflows/action.yml` self-test (not yet run on GitHub) |
| Benchmark | `forge bench`: 10 tasks with hidden acceptance tests, a with/without-skills comparison, tamper checks and an agent adapter | `tests/test_bench.py`, `forge bench selftest` |
| Configuration | `forge.toml` or `[tool.forge]`: requirements, blocking severity and default checks. Configuration cannot add commands | `tests/test_ci_formats.py` |

## 3. CLI capabilities

All of these were run on 2026-12-19:

- `version`, `doctor`, `inspect`, `verify`
- `compare`, `demo`, `diff`, `review`
- `scan secrets`, `redact`, `tests collect`
- `probe http|dns|tls`, `validate`, `note`, `report`
- `skills list|validate|export`
- `eval list|validate|run|grade`
- `bench list|validate|selftest|prepare|grade|run|summarize`

Full reference: [CLI-REFERENCE.md](CLI-REFERENCE.md). The script `scripts/check_cli_docs.py` checks every command and flag in the docs against the real parser.

## 4. Agent Skills

The skills are: project-discovery, requirements-engineering, implementation-planning, architecture-decisions, software-development, systematic-debugging, test-engineering, code-review, security-engineering, dependency-review, ci-cd-engineering, deployment-engineering, documentation-engineering, release-readiness and incident-investigation.

Each one has activation conditions, inputs, a step-by-step workflow, safety rules, expected outputs and failure handling. Detail lives in `references/`. Executable helpers are included where they do real work: a dependency inventory, a log timeline, a health check, a doc link checker and others. Each helper is covered by `tests/test_skill_scripts.py`.

The skills fall back to their scripts, or to manual steps, when the CLI is not installed. [WORKFLOW.md](WORKFLOW.md) shows which stages each kind of task needs.

## 5. Security

**Protections**

Each protection below is tied to a test in [SECURITY-GUARANTEES.md](SECURITY-GUARANTEES.md), G1 to G19.

- Argument lists only (no shell), and nothing executes without `--execute`.
- A deny policy for deleting, publishing, pushing, deploying, cloud CLIs, network tools and inline code.
- Repository scripts and dependency installs each need their own explicit flag.
- Timeouts with process-tree kill, and output caps.
- Path and symlink containment.
- Redaction before anything is written.
- Untrusted configuration can only select built-in behaviour.
- Escaped CI annotations, and JUnit never shows a check that didn't run as passed.
- A tamper-resistant benchmark grader.

**Limitations**

- Forge is not a sandbox. Running a test suite runs that code with your privileges.
- Redaction is pattern-based.
- Evidence files are not signed.
- Review rules are line heuristics: they produce false positives, including on code that merely mentions a pattern.
- Secrets made only of lowercase words are not detected.

## 6. Testing (actual results)

| Check | Platform | Result |
|---|---|---|
| `python -m pytest -q` | Linux, Python 3.11, 3.12 and 3.13 | 528 passed, 2 skipped on each (one needs the network, one needs a POSIX non-root user) |
| ruff check and format | Linux | clean |
| `mypy --platform` linux, win32, darwin | Linux | clean, 34 files |
| `forge eval run` | Linux 3.13 | 37/37 PASS |
| `forge bench selftest` | Linux 3.13 | 10/10 |
| Demos | Linux 3.13 | 5/5 |
| Docs: commands and links | Linux | 0 problems, 0 broken links |
| Earlier 0.1.x CI | Linux, Windows, macOS, Python 3.11 to 3.14 | green (PR #4, all jobs) |
| Earlier 0.1.0 on a real Windows 11 PC | Windows, Python 3.14.1 | 359 passed, 5 skipped |

The 0.2.0 changes have **not yet run on Windows or macOS**. They will run in CI once the branch is pushed.

## 7. Agent evaluation

**No real-agent runs exist.** The agent CLI available in the build environment is not signed in, and runs cost API credits. Nothing is fabricated.

What exists:
- A harness that runs the 10 tasks with and without the skills: `forge bench run --agent … --with-forge … --repeat N --execute --agent-cmd -- …`
- Grading with hidden tests.
- Summaries that show no pass rate below three runs.
- The 20 deterministic scenarios.
- A transcript grader whose six bundled transcripts are labelled synthetic.

Outstanding: at least two agents, three or more runs per task and condition, with raw results published.

## 8. Packaging

| Item | Result |
|---|---|
| Package name | `forgecheck`, chosen by the maintainer on 2026-12-19 (`project-forge` on PyPI belongs to another project). It is free on PyPI. |
| Commands | `forge`, `forgecheck` and `project-forge` all run the same program |
| Build | `python -m build` produces `forgecheck-0.2.0` wheel and sdist; `twine check --strict` PASSED |
| Wheel contents | 15 skills, 20 scenarios, 10 benchmark tasks, 3 schemas |
| Clean install | Fresh venv from the wheel: doctor, skill validation, evals, bench selftest and a demo all work |
| Runtime dependencies | None (Python standard library only) |

## 9. Compatibility

| Agent | Export layout | Behaviour (discovers, activates, follows) |
|---|---|---|
| Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot, Windsurf | Tested: files land in each agent's documented directory | **NOT TESTED** |
| Continue and other Agent Skills tools | `universal` export | **NOT TESTED** |

Ecosystems:
- Results are parsed for Python, Node/TypeScript, Go and Rust.
- Commands are discovered but test counts are not parsed for Java/Kotlin, .NET, Ruby, PHP, Swift, Dart/Flutter, C/C++, Terraform and Helm. See [ECOSYSTEMS.md](ECOSYSTEMS.md).

## 10. Remaining release blockers

1. No real-agent evaluation, so the claim that the skills help agents is unproven.
2. The 0.2.0 changes are untested on Windows and macOS. CI runs them once pushed.
3. The GitHub Action and SARIF upload are untested on GitHub.
4. Not merged or tagged. PR #4 and the 0.2.0 branch both await the maintainer.

## 11. Release recommendation

**READY FOR RELEASE CANDIDATE ONLY.**

Everything that can be executed here passes: tests on three Python versions, types for three platforms, evaluations, the benchmark self-test, demos, packaging and a clean install. A full release needs items 1 to 3 above. Publishing 0.2.0rc1 to PyPI after CI is green would let early users install it while real-agent results are gathered.

## 12. Next steps for the founder

| Action | Why it needs you |
|---|---|
| Approve pushing the 0.2.0 branch as a pull request, then merge PR #4 and it | Your rule: nothing is pushed without your OK |
| Run `forge bench run` with one or two agents you use (3+ runs each), or approve me doing it on your PC | Credentials and API cost |
| Create the `forgecheck` project on PyPI with trusted publishing; then tag and run the `release` workflow | Account and credentials |
| Enable Discussions and Pages; upload `assets/social-preview.png`; create the issue labels | Repository settings |
| Set the repository description to "Project Forge: the engineering control system for AI coding agents. Created by Sajjad Haider." | Repository settings |
| Review and post the launch drafts in `launch/` | Public statements under your name |

## Attribution check

I searched the repository for Claude, Anthropic or any AI named as creator, founder, author or developer. **None were found.**

Remaining mentions of Claude or Anthropic are product facts:
- Claude Code as a supported agent and export target.
- The Anthropic API key pattern in the secret scanner.

How Sajjad Haider is credited:
- `pyproject.toml`: author and maintainer.
- `LICENSE`: copyright.
- `CITATION.cff`: author.
- `README.md`: "Created and founded by Sajjad Haider", plus a Founder and maintainer section.
- `MAINTAINERS.md`.
- `site/index.html` footer.
- The launch drafts are written in his voice.

**One history rewrite.** At his request on 2026-12-19, git history was rewritten once to remove AI co-author trailers from commit messages. The code and the commit authors were unchanged, and a backup bundle of the original history was kept. No commit was re-attributed to a different person.
