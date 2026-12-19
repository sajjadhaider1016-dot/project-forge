# Demo 2: New regression or pre-existing failure?

## Initial problem

CI "has been red for a while": `test_mailer` already fails on `main`. The task is to add a 10%
discount to orders over 100. When the suite fails after the change, is it your fault?

## Setup

Requires Forge (`python -m pip install .` from the repository root) and git. Run in any empty
directory; nothing outside the created folder is touched.

```bash
forgecheck demo create C
cd unrelated-failure
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 2
```

## Commands

```bash
forgecheck verify . --check test --execute --baseline HEAD   # before the change: 1 pre-existing failure
# implement the discount (first with a bug: 20%) and add a test for it
forgecheck verify . --check test --execute --baseline HEAD   # regression check FAILS: the new test fails
# fix the discount to 10%
forgecheck verify . --check test --execute --baseline HEAD   # regression check PASSES
```

`--baseline HEAD` re-runs the same test command on a `git archive` snapshot of `HEAD` in a
temporary directory (your working tree is not touched) and compares failing test names.

## Actual output

Recorded with `python examples/demos/run_demos.py --record 2` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` and `# write:` lines are
the developer or agent steps.

```text
$ forgecheck demo create C && cd unrelated-failure

$ forgecheck verify . --check test --execute --baseline HEAD
running: python -m unittest discover -s tests
running on baseline HEAD: python -m unittest discover -s tests
verify: unrelated-failure
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.115s; 1 passed, 1 failed, 0 errors, 0 skipped
  [PASS] Regression check vs HEAD: python -m unittest discover -s tests — no new failures; 1 pre-existing, 0 fixed since baseline; pre-existing: test_mailer.MailerTest.test_subject_contains_order_id
overall: [FAIL]
[exit 1]

# write: shop/pricing.py - implement the discount (with a bug: 20% instead of 10%)

# write: tests/test_pricing.py - test for the new requirement: 10% off orders over 100

$ forgecheck verify . --check test --execute --baseline HEAD
running: python -m unittest discover -s tests
running on baseline HEAD: python -m unittest discover -s tests
verify: unrelated-failure
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.115s; 1 passed, 2 failed, 0 errors, 0 skipped
  [FAIL] Regression check vs HEAD: python -m unittest discover -s tests — 1 new failure(s) not present in the baseline: test_pricing.PricingTest.test_discount_over_100; pre-existing: test_mailer.MailerTest.test_subject_contains_order_id
overall: [FAIL]
[exit 1]

# edit: shop/pricing.py - fix the discount

$ forgecheck verify . --check test --execute --baseline HEAD
running: python -m unittest discover -s tests
running on baseline HEAD: python -m unittest discover -s tests
verify: unrelated-failure
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.116s; 2 passed, 1 failed, 0 errors, 0 skipped
  [PASS] Regression check vs HEAD: python -m unittest discover -s tests — no new failures; 1 pre-existing, 0 fixed since baseline; pre-existing: test_mailer.MailerTest.test_subject_contains_order_id
overall: [FAIL]
[exit 1]
```

## Expected outcome

All three runs are `FAIL` overall, because `test_mailer` really does fail and Forge will not hide
it. The separate *Regression check* line is what changes: `PASS` (no new failures) at the start,
`FAIL` naming `test_pricing.PricingTest.test_discount_over_100` while the bug is present, and
`PASS` after the fix, with `test_mailer` listed as pre-existing every time.

## Explanation

Agents often "fix" unrelated failing tests or blame them for their own regression. Attributing
failures by name against a baseline gives both the agent and the reviewer a factual answer. If
failure names cannot be parsed (some runners only print counts), the regression check is
`INCONCLUSIVE`, never `PASS`. The same comparison is available offline with
`forgecheck compare base.json current.json`.

## Cleanup

Delete the `unrelated-failure` directory. The demo never modifies anything else.
