# Hypothesis log

| # | Hypothesis | Prediction if true | Experiment | Result | Status |
|---|---|---|---|---|---|
| H1 | Renamed function not updated at call site | `grep` finds no definition of old name | `git grep -n "def parse_date"` | no match | supported |
| H2 | Circular import | Name exists; import order matters | `python -c "import app.utils"` in isolation | imports fine | refuted |

Rules:
- Every hypothesis must be falsifiable by an experiment you can run.
- Prefer experiments that discriminate between hypotheses.
- Record refuted hypotheses — they are evidence too.
- "Supported" ≠ "proven": keep testing until the fix + regression test confirm it.

Common discriminating experiments:
- Narrow the test selection (`-k`, single file) to remove ordering effects.
- `git bisect run <test command>` between a known-good and known-bad commit.
- Print types/values at the boundary where expectations diverge.
- Run with a clean environment (`env -i` on POSIX, new shell) to expose env-var dependence.
- Compare dependency versions (lockfile diff) between good and bad.
