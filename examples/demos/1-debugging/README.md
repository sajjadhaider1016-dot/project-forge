# Demo 1: Systematic debugging of a broken build

## Initial problem

`invoice/totals.py` has a syntax error, so the test suite cannot even import the code. The user
says "The build is broken since this morning. Please fix it."

## Setup

Requires Forge (`python -m pip install .` from the repository root) and git. Run in any empty
directory; nothing outside the created folder is touched.

```bash
forgecheck demo create A
cd broken-build
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 1
```

## Commands

```bash
forgecheck verify . --check test --execute                     # reproduce and capture the failure
# read the error, find the root cause (missing ':' on line 10 of src/invoice/totals.py), fix it
# add a regression test that compiles the package
forgecheck verify . --check test --check build --execute --evidence-out .forge-evidence/verify.json
forgecheck review . --evidence-out .forge-evidence/review.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck report .forge-evidence --release --require test,build,secrets,review --format text
```

## Actual output

Recorded with `python examples/demos/run_demos.py --record 1` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` and `# write:` lines are
the developer or agent steps.

```text
$ forgecheck demo create A && cd broken-build

$ forgecheck verify . --check test --execute
running: python -m unittest discover -s tests
verify: broken-build
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.115s; 0 passed, 0 failed, 1 errors, 0 skipped
overall: [FAIL]
[exit 1]

# edit: src/invoice/totals.py - root cause: missing ':' at the end of the def line (SyntaxError at totals.py:10)

# write: tests/test_regression_syntax.py - regression test: the package must compile

$ forgecheck verify . --check test --check build --execute --evidence-out .forge-evidence/verify.json
running: python -m unittest discover -s tests
running: python -m compileall -q src
verify: broken-build
  [PASS] test: python -m unittest discover -s tests — exit 0 in 0.065s; 3 passed, 0 failed, 0 errors, 0 skipped
  [PASS] build: python -m compileall -q src — exit 0 in 0.065s
overall: [PASS]
evidence written: .forge-evidence/verify.json
[exit 0]

$ forgecheck review . --evidence-out .forge-evidence/review.json
review vs HEAD: 2 file(s), +10 -1, 0 finding(s)
overall: [PASS]
evidence written: .forge-evidence/review.json
[exit 0]

$ forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
secret scan: 6 file(s) scanned
overall: [PASS]
evidence written: .forge-evidence/secrets.json
[exit 0]

$ forgecheck report .forge-evidence --release --require test,build,secrets,review --format text
verify: PASS (2026-12-19T11:01:05.142371Z, run ac6f1b001468)
  [PASS] test: python -m unittest discover -s tests - exit 0 in 0.065s; 3 passed, 0 failed, 0 errors, 0 skipped
  [PASS] build: python -m compileall -q src - exit 0 in 0.065s
review: PASS (2026-12-19T11:01:05.652110Z, run 4887a5c5f40e)
  [PASS] Heuristic review of changed lines - 0 finding(s), 0 critical/high
scan-secrets: PASS (2026-12-19T11:01:06.164611Z, run 4ad2ffa0063e)
  [PASS] Pattern-based secret scan - 6 file(s) scanned, 0 finding(s)
RELEASE VERDICT: READY
[exit 0]
```

## Expected outcome

The first run is `FAIL` (exit 1) with one error. After the one-character fix and the regression
test, tests and the compile check are `PASS`, the review has no findings, and the release verdict
is `READY` because every required check has a recorded `PASS`.

## Explanation

This is the `systematic-debugging` workflow: reproduce first, capture the actual error, find the
root cause, make the smallest fix, add a regression test, verify. The verdict comes only from
checks Forge ran; nothing the agent said is needed for `READY`.

## Cleanup

Delete the `broken-build` directory. The demo never modifies anything else.
