# Contributing to Project Forge

Thank you for helping. Forge's value depends on being trustworthy, so contributions are held to
one rule above all: **do not claim what you have not verified.**

## Your first contribution

1. Pick an issue labelled `good first issue`, or a task from the
   [contributor roadmap](docs/CONTRIBUTOR-ROADMAP.md). Comment that you are working on it.
2. Fork, then `git clone` your fork and follow *Development setup* below.
3. Make the change with a test. Run the checks below.
4. Open a pull request using the template; paste the commands you ran and their results.

New skills follow the [skill contribution process](docs/SKILL-CONTRIBUTION-GUIDE.md); start from
[templates/skill/](templates/skill/). How the community works: [docs/COMMUNITY-GUIDE.md](docs/COMMUNITY-GUIDE.md).

## Development setup

```bash
python -m venv .venv
. .venv/bin/activate                 # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Checks to run before a pull request

```bash
python -m ruff check src tests
python -m ruff format --check src tests
python -m mypy
python -m pytest -q
forgecheck skills validate --strict
forgecheck eval validate
forgecheck eval run
python examples/demos/run_demos.py
python scripts/check_cli_docs.py
python skills/documentation-engineering/scripts/check_docs.py .
```

CI runs the same commands (tests on Linux, Windows and macOS). In the pull request, paste what you ran
and the actual result; say which platforms you did not test.

## Rules for code

- The runtime stays standard-library only. A new dependency needs a clear justification.
- Never invoke a shell; pass argv lists to `forge.runner.run_command` and go through `check_policy`.
- Every new evidence-producing feature must use the five states and must not turn a skipped,
  missing or unparseable result into `PASS`.
- Anything written to evidence or the terminal that may contain external text must be redacted.
- New network access belongs only in `forge/probes.py` and must be opt-in per target.
- Add tests for failure paths (missing tools, malformed input, permission errors), not just the
  happy path. Security-relevant changes need an adversarial test in `tests/security/`.
- Update `docs/` and `CHANGELOG.md` when behaviour changes. Documentation that names a command must
  match the real CLI.

## Rules for skills and evaluations

Follow [docs/SKILL-AUTHORING.md](docs/SKILL-AUTHORING.md). Do not copy text from other skill
collections. Transcripts must be real recordings (`"provenance": "recorded"`) or clearly marked
synthetic examples. Never publish benchmark numbers that were not produced by a run you can share.

## Commits and pull requests

Small, focused commits with descriptive messages. By contributing you agree that your
contribution is licensed under the Apache License 2.0.

Please also read the [Code of Conduct](CODE_OF_CONDUCT.md) and the [Security Policy](SECURITY.md).
