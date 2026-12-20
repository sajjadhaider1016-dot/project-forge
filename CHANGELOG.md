# Changelog

All notable changes are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

Planned as 0.2.0; the first PyPI upload will be the release candidate 0.2.0rc1 (not published yet).

### Added (chat)
- `forgecheck ask` and `forgecheck chat`: ask questions about your code and get answers that cite
  `path:line`. Works with Claude (Anthropic SDK, optional `forgecheck[chat]` extra), OpenAI,
  Google Gemini, and local OpenAI-compatible servers such as Ollama. Files are chosen per question
  by local keyword search; secrets are redacted and `.env`/key files are never read; `--dry-run`
  shows what would be sent. Forge evidence can be included with `--evidence`. See docs/CHAT.md.
- Groq is supported and preferred when `GROQ_API_KEY` is set; its model is chosen from the
  models the key can use. With no key set, the chat window opens on a setup screen to choose a
  cloud provider and paste a key, optionally remembered in the user's profile. Local Ollama is
  used only with an explicit `--provider ollama`.
- `forgecheck chat` opens a chat window in the browser, served only on this computer (loopback
  address, per-run token, Host check, strict content security policy); `--terminal` keeps the
  terminal chat.

### Security (production-readiness round)
See [docs/SECURITY-REVIEW.md](docs/SECURITY-REVIEW.md).
- Programs are looked up only on absolute `PATH` entries. On Windows, a repository could
  previously plant `pytest.exe` and have it run instead of the real tool.
- Evidence that contradicts itself (a passing check with failed tests, zero tests, or a non-zero
  exit; a passing record with a failed check) is rejected by `validate`, `report` and `--release`.
- `taskkill` is called by its full System32 path.
- `--timeout`, `--max-files` and similar options reject zero, negative and non-finite values.
- `assert` statements on runtime paths replaced by explicit errors (they vanish under `python -O`).
- Text from repository files and command output can no longer send escape sequences to the
  terminal (clear screen, retitle, conceal) or reorder a line with bidirectional overrides; it is
  shown escaped in terminal output and Markdown/text reports.

### Changed (production-readiness round)
- `forgecheck` is the documented command everywhere; `forge` and `project-forge` remain aliases.
- Missing files and folders give exit code 2 with a clear message instead of a traceback or ERROR.
- Secret scanning no longer reports type annotations and code references; about 140 false
  positives across 2,344 files of popular packages dropped to 7.
- Demo recordings also update each demo README's output block.
- Old 0.1.0 reports are marked as historical; stale `docs/examples/` removed.

### Added (production-readiness round)
- Evaluation scenario U (tampered evidence); 21 scenarios, 39 checks.
- `tests/test_cli_robustness.py`, `tests/test_pathsearch.py`, `tests/test_terminal_safety.py`,
  `tests/test_action_local.py` (runs the GitHub Action's shell steps on example projects) and more
  redaction cases.
- The GitHub Action calls the installed `forgecheck` command.
- Docs: `SECURITY-REVIEW.md`, `PRODUCTION-READINESS-REPORT.md`, `TESTING.md`.

### Fixed (final completion round)
- `forge verify --baseline` and `forge compare` called a failing test "fixed" when it had only
  been skipped or deleted. They now report it as "not confirmed fixed" and the regression check is
  `INCONCLUSIVE`, naming the test. Demo 7 reproduces the case.
- Six skill helper scripts treated `--help` as a directory path; all nine now print usage and exit 0.
- `LICENSE`: the appendix carried a stray "Copyright 2025 Anthropic, PBC" line, which had arrived
  with the Apache template and was never an ownership statement. The appendix is the canonical
  Apache text again; ownership is stated in the new `NOTICE` file.

### Added (final completion round)
- `forge inspect` reports package managers (from lockfiles and wrappers), containers and
  infrastructure (Kubernetes manifests by content, Helm, Terraform, CloudFormation/SAM, Pulumi,
  Fly.io, Vercel, Netlify, Render, App Engine and others) and security-sensitive paths (CI
  workflows, Dockerfiles, auth, payment and credential code), each with the file it came from.
- Demos 6 (discovery) and 7 (a false "all tests pass" claim).
- Docs: `QUICKSTART.md`, `SKILLS.md`, `REAL-AGENT-EVALUATION-REPORT.md`, `FINAL-PRODUCT-AUDIT.md`;
  `COMPATIBILITY.md` now separates file-format, export, discovery and behavioural compatibility.
- `npx skills add sajjadhaider1016-dot/project-forge` tested: installs all 15 skills unchanged.
- Skill metadata `author` is now "Sajjad Haider".

### Added (0.2.0 work)
- `forge bench`: an agent benchmark with 10 tasks (bug fix, feature, regression, test generation,
  debugging, security, dependency, build, code review, release readiness), hidden acceptance
  tests, protected-file checks, an agent adapter and summaries that refuse pass rates under three runs.
- `forge report --format junit|sarif|github`, `--block-on`, `--project`.
- Project configuration in `forge.toml` or `[tool.forge]` (requirements, blocking severity,
  default checks). Configuration cannot add commands.
- A composite GitHub Action (`action.yml`), example workflows for pull requests, code scanning and
  GitLab, and a release workflow that builds, checks and checksums without publishing.
- Skills: `dependency-review`, `incident-investigation`, `architecture-decisions`, with
  evaluation scenarios R, S and T.
- Windsurf export target. Detection for Swift, Dart/Flutter, CMake, Terraform, Helm and more
  frameworks; `cargo clippy` and `tsc` lint/type-check discovery.
- Docs: configuration, CI integration, ecosystems, benchmarks, release process, FAQ, name
  evaluation and seven tutorials.

### Added (0.2.0 release-candidate work)
- Opt-in `forge verify --check format|audit|package` (check-only formatters, `pip-audit`/`npm audit`,
  `npm pack --dry-run`, `cargo package --list`).
- Release requirements `git-clean`, `format`, `audit` and `package`. `git-clean` uses the latest
  `forge inspect` record and ignores Forge's own evidence directories.
- Review rules: unsafe deserialization (Java, .NET, PHP, Ruby, Python), remote script piped to a
  shell, disabled JWT verification, disabled CSRF, privileged containers, containers running as
  root, dependencies installed from VCS or URLs, and removed test assertions. Every finding's
  detail now states the potential impact.
- `forge probe http --expect-header NAME[=TEXT]` and `--expect-final-url URL`.
- Docs: workflow guide (which stages a task needs; deployment claims as five facts), evidence
  schema reference, MAINTAINERS.md.

### Changed (0.2.0 work)
- Positioning: "the engineering control system for AI coding agents".
- The Python distribution is renamed from `project-forge` to `forgecheck` (`project-forge` on
  PyPI is an unrelated project). A `forgecheck` command is added; `forge` and `project-forge` still work.

### Fixed (0.2.0 work)
- Passing `pytest -q` runs were reported `INCONCLUSIVE` because the summary line was not
  recognised without `=` framing.
- The secret scanner reported quoted English sentences after a secret-like key as secrets.
- pytest summaries printed with Windows line endings (CRLF) were not recognised, so passing runs
  on Windows were reported `INCONCLUSIVE`. Found by the Action self-test in CI.

### Earlier unreleased work (trust and adoption round)

#### Added
- `forge verify --baseline REF` and `forge compare`: separate new test failures from
  pre-existing ones. Failing test names are now parsed from unittest, Go, cargo and Jest output.
- `forge demo list|create`: practice repositories from the bundled scenarios, with git history.
- Five reproducible demos (`examples/demos/`) with recorded output, re-run in CI.
- CI split into tests (Linux/Windows/macOS × Python 3.11–3.14, clean install on all three), lint
  (including mypy for all three platforms), security (adversarial tests, secret scan, pip-audit,
  CodeQL), skills/evaluations and documentation (links, CLI-doc consistency, demos).
- `scripts/check_cli_docs.py`; logo, icon and social preview; skill template; SUPPORT.md;
  trust, community, growth and launch documents; skill proposal issue template.

#### Fixed
- Secret scanner's assignment rule matched across line breaks and flagged type hints, dict keys,
  regex source and prose (19 false positives on Forge's own code).
- Python child processes no longer write `__pycache__` into the inspected repository, which also
  prevents stale bytecode after quick edits.
- `forge review`/`diff` outside a git repository now explain the problem instead of printing git's usage.
- Getting-started copied `__pycache__` into the practice repository.

## [0.1.0] — unreleased (first development version, not published)

### Added
- `forge` CLI (also `project-forge`): `version`, `doctor`, `inspect`, `verify`, `diff`, `review`,
  `scan secrets`, `redact`, `tests collect`, `probe http|dns|tls`, `validate`, `note`, `report`,
  `skills list|validate|export`, `eval list|validate|run|grade`.
- Evidence schema `forge.evidence` 1.0 with five verification states, redaction, atomic writes,
  Markdown/text/JSON reports and a release verdict computed only from recorded evidence.
- Execution policy `forge-default-v1`: dry run by default, argv-only execution, timeouts with
  process-tree kill, output caps, deny lists for destructive, publishing, infrastructure,
  installation and network commands.
- Twelve skills: project-discovery, requirements-engineering, implementation-planning,
  software-development, systematic-debugging, test-engineering, code-review,
  security-engineering, ci-cd-engineering, deployment-engineering, documentation-engineering,
  release-readiness; seven helper scripts.
- Skill validator (spec + strict Forge rules + prompt-injection lint) and exporter for
  Claude Code, Codex, Gemini CLI, Cursor and GitHub Copilot directory layouts.
- Evaluation engine: 17 scenarios, 16 fixture repositories, 32 deterministic checks, transcript
  schema and grader, 6 synthetic example transcripts.
- Test suite (pytest), lint (ruff), type checking (mypy strict), CI workflow for Linux, Windows
  and macOS.
- Documentation set under `docs/`.

### Fixed during development
- Release verdict could be `READY` when the secret scan failed with only medium/low findings.
- Bundled skills and scenarios were not found when installed from a wheel.
- `forge` printed a traceback when its output pipe was closed early.
