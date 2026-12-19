# Testing guide

How Project Forge is tested, what each layer proves, and how to run it. Results for the current
version are in [PRODUCTION-READINESS-REPORT.md](PRODUCTION-READINESS-REPORT.md).

## Layers

| Layer | Command | What it proves | What it does not prove |
|---|---|---|---|
| Unit and integration tests | `python -m pytest -q` | Each module and CLI command behaves as specified, including failure paths, malformed input and adversarial cases (`tests/security/`) | Behaviour of AI agents |
| Terminal safety | `python -m pytest -q tests/test_terminal_safety.py` | Escape sequences and bidirectional overrides from repository files are shown escaped, not executed by the terminal | |
| GitHub Action steps | `python -m pytest -q tests/test_action_local.py` | The Action's real bash steps against a passing and a broken example project: verdict output, exit code, every artifact, `fail-on`, rejected input | Linux and macOS (bash) |
| CLI robustness | `python -m pytest -q tests/test_cli_robustness.py` | Missing files, bad numbers, bad configuration, paths with spaces and Unicode, JSON output and large trees give the documented exit codes and never a traceback | |
| Lint and types | `ruff check src tests`, `ruff format --check src tests`, `mypy --platform linux|win32|darwin src` | Style and static typing on all three platforms' code paths | Runtime behaviour |
| Skill validation | `forgecheck skills validate --strict` | Every skill meets the Agent Skills specification and Forge's safety rules | That an agent uses the skill well |
| Skill scripts | `tests/test_skill_scripts.py` | Every helper script runs, answers `--help` and gives correct JSON on real fixtures | |
| Deterministic evaluations | `forgecheck eval run` | Forge's tools give the right status on 21 realistic broken repositories | Agent behaviour |
| Transcript grading | `forgecheck eval grade --transcript FILE` | A recorded agent run met a scenario's rubric | Anything about runs that were not recorded |
| Benchmark self-test | `forgecheck bench selftest` | Every benchmark task fails at its start and passes with the reference solution | Agent performance |
| Demos | `python examples/demos/run_demos.py` | Seven end-to-end walk-throughs give the documented exit codes; `--record` refreshes their output in the READMEs | |
| Documentation | `python scripts/check_cli_docs.py`, `python skills/documentation-engineering/scripts/check_docs.py . --exclude=evals/fixtures --exclude=bench/tasks` | Every documented command and flag exists; relative links resolve | Prose accuracy |
| Packaging | `python -m build`, `twine check --strict dist/*`, install the wheel or sdist in a fresh venv, run `forgecheck doctor` | The artifacts install and the bundled skills, schemas, scenarios and tasks are present | |
| Real agents | `forgecheck bench run ... --execute` | How a real agent performs with and without the skills | **Not run yet**; see [REAL-AGENT-EVALUATION-REPORT.md](REAL-AGENT-EVALUATION-REPORT.md) |

## Running everything locally

```bash
python -m pip install -e ".[dev]"
python -m ruff check src tests && python -m ruff format --check src tests
python -m mypy --platform linux src && python -m mypy --platform win32 src && python -m mypy --platform darwin src
python -m pytest -q
forgecheck skills validate --strict
forgecheck eval run
forgecheck bench selftest
python examples/demos/run_demos.py
python scripts/check_cli_docs.py
```

Coverage (optional, not a gate): `python -m pip install coverage`, then
`coverage run --source=src/forge -m pytest -q` and `coverage report`. On 2026-12-19 line coverage
was 86% overall; the least covered modules are `probes.py` (72%, network paths) and
`inspect/detect.py` (77%, ecosystems without fixtures).

## Skipped tests

Two tests skip by design, and the reason is printed:

| Test | Skips when | Why |
|---|---|---|
| `tests/test_probes.py` network test | `FORGE_NETWORK_TESTS` is not `1` | It contacts a real public host; CI and offline machines should not depend on the internet |
| `tests/test_inspect.py::test_unreadable_manifest` | on Windows or as root | It needs a file the current user cannot read, which root and Windows ACLs do not give |

No test is skipped to hide a failure. Do not add `skip` or `xfail` to make a run green.

## Continuous integration

`tests.yml` runs the test suite on Ubuntu, Windows and macOS with Python 3.11 to 3.14 and installs
the built wheel in a clean environment on each OS. `lint.yml`, `security.yml` (CodeQL, pip-audit,
secret scan), `skill-validation.yml`, `documentation.yml` (docs checks and demos) and `action.yml`
(the GitHub Action against its own fixture) run on every push and pull request.

## Writing tests

- Test failure paths, not only the happy path.
- Do not mock the thing under test: run real commands on fixture repositories
  (`conftest.copy_fixture`), as the existing tests do.
- A security fix needs a test that fails on the old code.
- New evaluation scenarios go in `evals/scenarios/` with a fixture in `evals/fixtures/`.
