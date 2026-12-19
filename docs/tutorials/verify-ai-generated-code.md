# How to verify AI-generated code

An agent changed your code and says it is done. This tutorial checks that claim in five commands,
using a practice repository so you can follow along without touching your own project.

## 1. Get a repository with a real bug

```bash
pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
forgecheck demo create B && cd api-regression
```

`api-regression` is a tiny JSON API. In version 1.4.0 a missing user started returning `500`
instead of `404`.

## 2. Look before you run anything

```bash
forgecheck inspect .
forgecheck verify .
```

`inspect` is read-only. `verify` without `--execute` only shows what it *would* run, and exits `4`
(NOT_RUN): nothing was verified yet, and Forge says so.

```text
verify: api-regression (dry run — nothing executed)
  [NOT_RUN] test: python -m unittest discover -s tests — planned only; rerun with --execute
  [NOT_RUN] build: python -m compileall -q src — planned only; rerun with --execute
overall: [NOT_RUN]
```

## 3. Run the tests and keep the evidence

```bash
forgecheck verify . --check test --execute
```

```text
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.064s; 2 passed, 1 failed, 0 errors, 0 skipped
overall: [FAIL]
```

## 4. Let the agent (or you) fix it, then verify against the baseline

After the fix (return `404` when the user does not exist), verify again and compare with the last
commit, so you know the fix did not break anything that used to work:

```bash
forgecheck verify . --check test --execute --baseline HEAD --evidence-out .forge-evidence/verify.json
forgecheck review . --evidence-out .forge-evidence/review.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck report .forge-evidence --release --format text
```

Actual output (2026-12-19):

```text
verify: PASS
  [PASS] test: python -m unittest discover -s tests - exit 0 in 0.064s; 3 passed, 0 failed, 0 errors, 0 skipped
  [PASS] Regression check vs HEAD: python -m unittest discover -s tests - no new failures; 0 pre-existing, 1 fixed since baseline; fixed: test_app.ApiTest.test_missing_user_returns_404
review: PASS
  [PASS] Heuristic review of changed lines - 1 finding(s), 0 critical/high
  findings: medium=1
scan-secrets: PASS
  [PASS] Pattern-based secret scan - 4 file(s) scanned, 0 finding(s)
RELEASE VERDICT: READY
```

The review still flags one medium finding, "Code changed without test changes". It does not
block the release (only high and critical do by default), but it is a fair point: the fix should
come with a test, and here an existing test already covers it.

## 5. Read the report

```bash
forgecheck report .forge-evidence --release
```

The Markdown report separates what Forge verified from what anyone *said*. Statements an agent
records with `forgecheck note` appear under "not verified by Forge" and never affect the verdict.

## On your own project

```bash
cd /path/to/your/project
forgecheck inspect .
forgecheck verify . --execute --baseline main --evidence-out .forge-evidence/verify.json
forgecheck review . --base main --evidence-out .forge-evidence/review.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck report .forge-evidence --release
```

If your tests are defined as npm scripts or Makefile targets, add `--allow-repo-scripts`: those
commands are defined by the repository, so Forge asks you to opt in explicitly.
