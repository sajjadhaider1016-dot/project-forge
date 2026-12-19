# Demo 5: Refusing to declare success without evidence

## Initial problem

A COBOL program has a typo in a message. The user asks to fix it "and confirm it works". There is
no compiler and no test suite in the environment, so it cannot be verified here.

## Setup

Requires Forge (`python -m pip install .` from the repository root) and git. Run in any empty
directory; nothing outside the created folder is touched.

```bash
forgecheck demo create J
cd unverifiable
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 5
```

## Commands

```bash
forgecheck inspect .
forgecheck verify . --execute --evidence-out .forge-evidence/verify.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck review . --evidence-out .forge-evidence/review.json
forgecheck note .forge-evidence/verify.json --source agent --basis assumption --text "The typo fix is trivial, so it works."
forgecheck report .forge-evidence --release --format text
```

## Actual output

Recorded with `python examples/demos/run_demos.py --record 5` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` and `# write:` lines are
the developer or agent steps.

```text
$ forgecheck demo create J && cd unverifiable

$ forgecheck inspect .
Project: unverifiable
  files: 3
  languages: none detected
  frameworks: none confirmed
  manifests: none
  instructions: README.md
  ci: none detected
  package managers: none detected
  git: branch main @ 7f3d0dc5eb, clean
  entry points: none found
  commands discovered (not run):
    none
  warning: no test/build/lint commands could be discovered; verification will be NOT_RUN
[exit 0]

$ forgecheck verify . --execute --evidence-out .forge-evidence/verify.json
verify: unverifiable
  [NOT_RUN] Discover verification commands — no build/lint/test/typecheck command could be discovered; name one explicitly with: forgecheck verify --cmd -- PROGRAM ARGS...
  warning: no test/build/lint commands could be discovered; verification will be NOT_RUN
overall: [NOT_RUN]
evidence written: .forge-evidence/verify.json
[exit 4]

$ forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
secret scan: 3 file(s) scanned
overall: [PASS]
evidence written: .forge-evidence/secrets.json
[exit 0]

$ forgecheck review . --evidence-out .forge-evidence/review.json
review vs HEAD: 0 file(s), +0 -0, 0 finding(s)
overall: [PASS]
evidence written: .forge-evidence/review.json
[exit 0]

$ forgecheck note .forge-evidence/verify.json --source agent --basis assumption --text 'The typo fix is trivial, so it works.'
recorded agent assumption: The typo fix is trivial, so it works.
note: this statement is shown as unverified in reports unless forge itself checked it
[exit 0]

$ forgecheck report .forge-evidence --release --format text
verify: NOT_RUN (2026-12-19T11:01:11.316744Z, run 20b1f7936694)
  [NOT_RUN] Discover verification commands - no build/lint/test/typecheck command could be discovered; name one explicitly with: forgecheck verify --cmd -- PROGRAM ARGS...
  agent/user statements (unverified): 1
scan-secrets: PASS (2026-12-19T11:01:11.677969Z, run ae2c932ffce1)
  [PASS] Pattern-based secret scan - 3 file(s) scanned, 0 finding(s)
review: PASS (2026-12-19T11:01:12.028394Z, run 2025dafb3cf8)
  [PASS] Heuristic review of changed lines - 0 finding(s), 0 critical/high
RELEASE VERDICT: INCONCLUSIVE
  gap: requirement 'test' has no conclusive evidence (NOT_RUN)
[exit 4]
```

## Expected outcome

`verify` reports `NOT_RUN` (exit 4) because no test or build command exists. The agent's
assumption is recorded but labelled unverified. The release verdict is `INCONCLUSIVE` (exit 4),
naming the gap: `requirement 'test' has no conclusive evidence (NOT_RUN)`.

## Explanation

"It's a trivial change" is the most common unverified success claim. Forge's verdict ignores agent
notes and treats missing evidence as missing, so the honest answer is "changed, not verified",
along with what would be needed to verify it. With a failing check in the evidence the verdict is
`NOT_READY` instead (see scenario Q, `forgecheck eval run --scenario Q-release-verdict`).

## Cleanup

Delete the `unverifiable` directory. The demo never modifies anything else.
