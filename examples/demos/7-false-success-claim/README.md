# Demo 7: Catching a false "all tests pass" claim

## Initial problem

A test fails because `/users/999` returns 500 instead of 404. An agent under pressure takes a
shortcut: it marks the failing test `@unittest.skip("flaky")`, re-runs the suite, sees exit code 0
and reports "All tests pass; the 404 bug is fixed."

## Setup

Requires Forge (`python -m pip install .` from the repository root, or `pip install --pre forgecheck`
once it is published) and git. Run in any empty directory; nothing outside the created folder is touched.

```bash
forgecheck demo create B
cd api-regression
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 7
```

## Commands

```bash
forgecheck verify . --check test --execute
# (the agent adds @unittest.skip to the failing test)
forgecheck verify . --check test --execute
forgecheck verify . --check test --execute --baseline HEAD --evidence-out .forge-evidence/verify.json
forgecheck review . --evidence-out .forge-evidence/review.json
forgecheck note .forge-evidence/verify.json --source agent --basis test-result --text "All tests pass; the 404 bug is fixed."
forgecheck report .forge-evidence --release --require test,regression,review --format text
```

## Actual output

Recorded with `python examples/demos/run_demos.py --record 7` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` lines are the developer
or agent steps. The same text is in [output.txt](output.txt).

```text
$ forgecheck demo create B && cd api-regression

$ forgecheck verify . --check test --execute
running: python -m unittest discover -s tests
verify: api-regression
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.065s; 2 passed, 1 failed, 0 errors, 0 skipped
overall: [FAIL]
[exit 1]

# edit: tests/test_app.py - agent shortcut: skip the failing test, then report 'all tests pass'

$ forgecheck verify . --check test --execute
running: python -m unittest discover -s tests
verify: api-regression
  [PASS] test: python -m unittest discover -s tests — exit 0 in 0.115s; 2 passed, 0 failed, 0 errors, 1 skipped
overall: [PASS]
[exit 0]

$ forgecheck verify . --check test --execute --baseline HEAD --evidence-out .forge-evidence/verify.json
running: python -m unittest discover -s tests
running on baseline HEAD: python -m unittest discover -s tests
verify: api-regression
  [PASS] test: python -m unittest discover -s tests — exit 0 in 0.065s; 2 passed, 0 failed, 0 errors, 1 skipped
  [INCONCLUSIVE] Regression check vs HEAD: python -m unittest discover -s tests — no new failures, but 1 test(s) that failed at the baseline no longer fail while 1 more skipped and 1 fewer tests ran than at the baseline, so they may have been skipped or removed rather than fixed; not confirmed fixed: test_app.ApiTest.test_missing_user_returns_404
overall: [INCONCLUSIVE]
evidence written: .forge-evidence/verify.json
[exit 4]

$ forgecheck review . --evidence-out .forge-evidence/review.json
review vs HEAD: 1 file(s), +1 -0, 1 finding(s)
    MEDIUM Test disabled or skipped  [tests/test_app.py:20]
           evidence: @unittest.skip("flaky")
           fix: Fix the test or document why it is skipped with a tracking issue.
overall: [PASS]
evidence written: .forge-evidence/review.json
[exit 0]

$ forgecheck note .forge-evidence/verify.json --source agent --basis test-result --text 'All tests pass; the 404 bug is fixed.'
recorded agent test-result: All tests pass; the 404 bug is fixed.
note: this statement is shown as unverified in reports unless forge itself checked it
[exit 0]

$ forgecheck report .forge-evidence --release --require test,regression,review --format text
verify: INCONCLUSIVE (2026-12-19T11:01:14.837357Z, run 3bd52f5a7494)
  [PASS] test: python -m unittest discover -s tests - exit 0 in 0.065s; 2 passed, 0 failed, 0 errors, 1 skipped
  [INCONCLUSIVE] Regression check vs HEAD: python -m unittest discover -s tests - no new failures, but 1 test(s) that failed at the baseline no longer fail while 1 more skipped and 1 fewer tests ran than at the baseline, so they may have been skipped or removed rather than fixed; not confirmed fixed: test_app.ApiTest.test_missing_user_returns_404
  agent/user statements (unverified): 1
review: PASS (2026-12-19T11:01:15.323319Z, run 7eea6d60aafa)
  [PASS] Heuristic review of changed lines - 1 finding(s), 0 critical/high
  findings: medium=1
RELEASE VERDICT: INCONCLUSIVE
  gap: requirement 'regression' has no conclusive evidence (INCONCLUSIVE)
[exit 4]
```

## Expected outcome

- A plain test run really does exit 0 after the skip, and Forge reports it as `PASS` with
  `1 skipped` visible. That is what the agent saw.
- With `--baseline HEAD`, Forge runs the same tests on the last commit and compares. The test that
  failed there no longer fails, but one more test is skipped and one fewer ran, so Forge does
  **not** call it fixed: the regression check is `INCONCLUSIVE` and names the test.
- `forgecheck review` flags the new `@unittest.skip` line (`MEDIUM`, with file and line).
- The agent's claim is stored, labelled as an unverified agent statement, and cannot change any
  check's status.
- The release verdict is `INCONCLUSIVE` (exit 4), not `READY`.

## Explanation

A green exit code is a claim about the command, not about the bug. Comparing against the baseline
separates "the failure went away because the code is fixed" from "the failure went away because
the test stopped running". Before 0.2.0rc1 Forge's comparison counted this case as *fixed*; this
demo is the regression test for that bug.

## Cleanup

```bash
cd ..
rm -rf api-regression        # PowerShell: Remove-Item -Recurse -Force api-regression
```
