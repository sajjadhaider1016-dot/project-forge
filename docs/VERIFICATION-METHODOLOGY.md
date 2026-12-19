# Verification Methodology

How Forge decides what counts as verified. The rules are the same in the CLI, the evidence schema,
the reports and the skills.

## 1. Five states, never merged

| State | Meaning | Example |
|---|---|---|
| `PASS` | A check ran and its success criteria were observed | tests ran, ≥1 passed, 0 failed |
| `FAIL` | A check ran and failed | a test failed; a probe got 503 |
| `INCONCLUSIVE` | Something ran but cannot prove success | exit 0 with zero tests collected; unparseable test output; probe timeout |
| `NOT_RUN` | Nothing was executed | dry run; tool not installed; command blocked or gated |
| `ERROR` | The tool could not do its job | timeout, crash, unreadable input |

Aggregation: any `FAIL` → `FAIL`; else any `ERROR` → `ERROR`; else any `INCONCLUSIVE`/`NOT_RUN` →
`INCONCLUSIVE` (or `NOT_RUN` if nothing passed); else `PASS`. Zero checks is `NOT_RUN`. There is no
score: a score would let three passes hide one failure.

## 2. Who established a statement

Every evidence record separates:

- **Checks**: what Forge executed or inspected, with argv, exit code, duration and output tail.
- **Findings**: issues Forge detected, with file, line and evidence.
- **Claims** (`forgecheck note`): what an agent or user stated, with a basis (`observed`, `assumption`,
  `hypothesis`, `user-provided`, …). Reports print them under *"not verified by Forge"* whatever
  basis is given.

## 3. Test results

A test command's exit code is combined with its parsed summary. Exit 0 is not enough: Forge needs
to see tests run. Zero tests, all skipped, or an unrecognised summary is `INCONCLUSIVE`.

## 4. Regressions

`forgecheck verify --baseline REF` runs the same test command on a snapshot of `REF` and compares the
sets of failing test names:

- new failures (fail now, passed or absent at the baseline) → regression check `FAIL`;
- only pre-existing failures → regression check `PASS`; the test check itself stays `FAIL`;
- names unknown or incomplete → `INCONCLUSIVE`.

## 5. Release verdict

`forgecheck report --release` computes:

- `NOT_READY` if any required check is `FAIL`/`ERROR`, any critical/high finding exists, or Forge
  recorded errors;
- `INCONCLUSIVE` if a required check is missing, `NOT_RUN` or `INCONCLUSIVE`;
- `READY` only when every requirement (default: `test`, `secrets`, `review`) has a recorded `PASS`.

## 6. Reproducibility

Evidence includes the tool version, schema version, run ID, timestamp, argv and environment
facts (OS, Python version; never environment variable values). Reports are rendered
deterministically from the same evidence files. Demos and evaluation scenarios are re-run in CI.

## 7. What this method cannot establish

That tests are good, that a passing build means correct behaviour, or that an agent reasoned
correctly. It establishes what was run and what was observed, and it refuses to fill the gaps.
