# Demo 3: Evidence-backed code review

## Initial problem

An uncommitted change to `app/orders.py` adds a search function and a rates call. The user asks:
"Please review my change before I merge."

## Setup

Requires Forge (`python -m pip install .` from the repository root) and git. Run in any empty
directory; nothing outside the created folder is touched.

```bash
forgecheck demo create N
cd review-diff
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 3
```

## Commands

```bash
forgecheck diff .
forgecheck review .
```

## Actual output

Recorded with `python examples/demos/run_demos.py --record 3` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` and `# write:` lines are
the developer or agent steps.

```text
$ forgecheck demo create N && cd review-diff

$ forgecheck diff .
diff vs HEAD: 1 file(s), +12 -0
  modified  +12    -0     app/orders.py
[exit 0]

$ forgecheck review .
review vs HEAD: 1 file(s), +12 -0, 4 finding(s)
      HIGH TLS certificate verification disabled  [app/orders.py:17]
           evidence: return requests.get("https://rates.example.invalid", verify=False).json()
           fix: Keep verification on; trust a specific CA bundle instead.
    MEDIUM Code changed without test changes  [(change set)]
           evidence: app/orders.py
           fix: Add or update tests covering the change, or state why existing tests cover it.
    MEDIUM Debugger breakpoint left in code  [app/orders.py:12]
           evidence: breakpoint()
           fix: Remove the breakpoint.
    MEDIUM SQL built from string formatting  [app/orders.py:13]
           evidence: return conn.execute(f"SELECT id FROM orders WHERE note LIKE '%{term}%'").fetchall()
           fix: Use parameterised queries.
overall: [FAIL]
[exit 1]
```

## Expected outcome

`forgecheck review` exits 1 with four findings, each with severity, `file:line`, the offending line as
evidence and a remediation: TLS verification disabled (`verify=False`, high), SQL built with an
f-string (medium), a leftover `breakpoint()` (medium), and code changed without test changes
(medium).

## Explanation

These are heuristic, line-level rules, not a full code review: they cannot judge design or logic.
The `code-review` skill tells the agent to use them as a starting point, then read the change,
reproduce suspected bugs and report each finding with evidence, without inflating style
preferences into critical bugs.

## Cleanup

Delete the `review-diff` directory. The demo never modifies anything else.
