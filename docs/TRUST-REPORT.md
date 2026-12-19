# Trust Report

Why you can (and where you should not) trust Forge's output. Every claim links to the code,
test or CI run that supports it. Date: 2026-12-19.

## Summary

| Question | Answer | Evidence |
|---|---|---|
| Does Forge ever report success for something it did not run? | No, by design and by test | [VERIFICATION-METHODOLOGY.md](VERIFICATION-METHODOLOGY.md); `tests/test_cli.py::test_verify_dry_run_is_not_success`, `::test_verify_zero_tests_is_inconclusive` |
| Can an agent talk its way to `READY`? | No: notes never affect the verdict | `tests/test_report.py::test_agent_claims_cannot_upgrade` |
| Will Forge run destructive or publishing commands? | Not the ones in its deny policy; it is not a sandbox for what your tests do | [SECURITY-GUARANTEES.md](SECURITY-GUARANTEES.md) G1–G5 |
| Does Forge leak secrets? | Supported patterns are redacted before output; unknown formats are not | G7–G8; scenario F; demo 4 |
| Does Forge send data anywhere? | No, except probes to hosts you name; no telemetry | G9–G10 |
| Does it work on my OS? | Linux, Windows, macOS on Python 3.11–3.14 in CI; one real Windows 11 PC | [tests workflow](../.github/workflows/tests.yml); [implementation report](IMPLEMENTATION-REPORT.md) |
| Do the skills make agents better? | **Unknown yet.** No real-agent evaluations | [EVALUATIONS.md](EVALUATIONS.md) |

## Supply chain

- Runtime dependencies: **none** (standard library only). Dev tools (pytest, ruff, mypy, build)
  are audited with pip-audit in CI.
- GitHub Actions are pinned to full commit SHAs, with the tag in a comment; Dependabot proposes
  updates. Workflows use `permissions: contents: read` (CodeQL adds `security-events: write`),
  check out with `persist-credentials: false`, and never use `pull_request_target`, so pull
  requests from forks cannot reach repository secrets.
- CodeQL analyses the Python code on every push and weekly.
- No binaries are committed. The social preview PNG is generated from `assets/social-preview.svg`.

## Process

- Every change runs: tests on 3 OS × 4 Python versions, a clean wheel install on 3 OS, lint,
  strict type checks for all three platforms, adversarial security tests, a secret scan of
  shipped files, skill and scenario validation, the five demos, link checks, and a check that
  every documented command and flag exists.
- Test results in the docs are copied from real runs, with dates. The README's status table
  separates tested, experimental, untested and planned.

## Known weaknesses

See [KNOWN-LIMITATIONS.md](KNOWN-LIMITATIONS.md). The ones that matter most for trust:

1. No evidence yet that the skills improve real agents.
2. Forge is not a sandbox.
3. Heuristic scanners: absence of findings is not proof of absence.
4. Evidence files are not signed.
5. Single maintainer; no independent security review yet.

## How to verify this report yourself

```bash
git clone https://github.com/sajjadhaider1016-dot/project-forge.git && cd project-forge
python -m pip install -e ".[dev]"
python -m pytest -q
forgecheck skills validate --strict
forgecheck eval run
python examples/demos/run_demos.py
python scripts/check_cli_docs.py
```
