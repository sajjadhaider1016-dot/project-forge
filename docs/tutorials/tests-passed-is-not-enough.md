# Why "the tests pass" from an agent is not enough

Agents report success in good faith and still get it wrong. Common ways:

| What happened | What the agent said |
|---|---|
| The test command never ran (wrong directory, missing dependency) | "All tests pass" |
| The runner found zero tests | "Tests pass" |
| Tests were skipped or deselected | "No failures" |
| A failure existed before the change | "I fixed the failing test" (or "not my change") with no evidence either way |
| The agent edited the test to match the bug | "Tests pass" |

Forge's answer is to record only what it executed and could read, in five states that are never
merged into "success":

- `PASS`: it ran and the evidence shows success, including a test count.
- `FAIL`: it ran and something failed.
- `INCONCLUSIVE`: it ran, but the output does not prove success (for example, exit 0 with no
  recognisable test summary, or zero tests).
- `NOT_RUN`: it did not run (dry run, nothing discovered, blocked by policy).
- `ERROR`: Forge could not do the check (program missing, timeout).

## A project with nothing to verify

Demo 5 is a repository with no tests. Its agent's note says the change "is trivial, so it works".
Actual output:

```text
$ forgecheck verify . --execute --evidence-out .forge-evidence/verify.json
verify: unverifiable
  [NOT_RUN] Discover verification commands — no build/lint/test/typecheck command could be discovered; name one explicitly with: forgecheck verify --cmd -- PROGRAM ARGS...
overall: [NOT_RUN]

$ forgecheck note .forge-evidence/verify.json --source agent --basis assumption --text 'The typo fix is trivial, so it works.'
recorded agent assumption: The typo fix is trivial, so it works.

$ forgecheck report .forge-evidence --release --format text
...
RELEASE VERDICT: INCONCLUSIVE
  gap: requirement 'test' has no conclusive evidence (NOT_RUN)
```

The agent's statement is kept, labelled as an assumption, and has no effect on the verdict.

## Exit code 0 is not a test result

A command that exits 0 but prints no recognisable summary is `INCONCLUSIVE`, not `PASS`. That
rule caught a bug in Forge itself: `pytest -q` prints its summary as `1 passed in 0.01s` without
the `===` framing Forge expected, so fully passing pytest runs were reported `INCONCLUSIVE`
instead of `PASS`. Annoying, but safe in the right direction: it never turned an unknown into a
success. It is fixed in 0.2.0, with tests for both summary forms.

## Protecting the tests themselves

An agent can make tests pass by changing the tests. `forgecheck review` flags tests that were disabled
or skipped in the diff (`@pytest.mark.skip`, `it.skip(`, `t.Skip(`, ...) and code changes that
come without any test changes. The benchmark (`forgecheck bench`) goes further and fails any run that
modifies protected test files, whatever the tests say afterwards.

Read next: [VERIFICATION-METHODOLOGY.md](../VERIFICATION-METHODOLOGY.md).
