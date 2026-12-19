---
name: test-engineering
description: Discovers a project's existing test tooling and conventions, then designs and writes unit, integration, API, end-to-end, regression, negative, security and (where appropriate) performance tests, builds fixtures and investigates flaky tests - reporting only results that were actually executed. Use when adding or improving tests, when a change needs test coverage, or when tests are flaky or slow.
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.1.0"
---

# Test Engineering

## Scope

Test strategy, test code, fixtures and test-result interpretation. Uses the
project's existing framework; never assumes pytest, Jest or any other tool.

## Inputs

- What behaviour needs coverage (requirement, bug, diff).
- Discovered test tooling (`forgecheck inspect --json` → `commands`, `frameworks`;
  or `python scripts/inventory_tests.py .`).

## Workflow

1. **Discover the existing tooling first**: framework (from manifests/config),
   test locations, naming pattern, fixtures/factories, markers, how CI runs
   tests. Run `python scripts/inventory_tests.py .` for counts and skip markers.
2. **Run the existing suite once** (or the relevant subset) to get a baseline.
   Record pass/fail/skip counts from the runner's own summary
   (`forgecheck verify --execute --check test`, or `forgecheck tests collect report.xml`).
3. **Choose test levels** using [references/test-levels.md](references/test-levels.md):
   the cheapest level that can observe the behaviour; add a higher level only
   for integration risk.
4. **Design cases**: happy path, boundaries, invalid input, permission
   denied, error/timeout paths, idempotency/concurrency where state changes,
   and a regression case per fixed bug.
5. **Design fixtures** that are minimal, deterministic and isolated: no
   network, fixed time/seed, temp directories, factories over shared global
   data. See [references/fixtures-and-doubles.md](references/fixtures-and-doubles.md).
6. **Write tests in the project's style** (same framework, layout, naming).
   Assert on behaviour and outputs, not implementation details.
7. **Prove the test can fail**: for new tests guarding a fix or feature,
   show it failing against the unfixed code (or with the assertion inverted)
   once, then passing.
8. **Run and record** the exact command and the runner summary.
9. **Flaky tests**: quantify (run N times), classify the cause, fix the cause;
   quarantine only with the user's agreement and a tracking issue.

## Outputs

- Test code and fixtures.
- A test report: command(s) run, runner summary counts, new tests and what
  each protects, known gaps.

## Safety

- Never report counts you did not observe. If the runner's summary could not
  be read, the result is INCONCLUSIVE, not PASS.
- Zero tests collected is not a pass.
- Tests must not hit production systems or real third-party APIs; use local
  doubles or sandboxes the user designates.
- Do not delete, skip or weaken existing tests to make a run green.
- Security tests stay defensive and local (see `security-engineering`).

## Verification

- Baseline and final runs recorded with commands and counts.
- Each new test was observed failing at least once for the right reason.
- New tests pass three consecutive runs (no new flakiness).
- Skipped tests are listed with reasons.

## Failure handling

| Situation | Response |
|---|---|
| No test framework present | Propose the ecosystem's standard minimal option (e.g. stdlib `unittest`, `node:test`, `go test`) and ask before adding a dependency. |
| Test runner missing locally | Report NOT_RUN with the missing tool; do not install silently. |
| Existing unrelated failures | Report them separately as pre-existing; do not fix opportunistically without asking. |
| Test needs external service | Use a fake/contract test; mark true end-to-end coverage as a gap. |

## Examples

**Request:** "Add tests for the discount calculator."

**Good:** discovers `vitest` from `package.json` devDependencies and
`*.test.ts` naming; adds `discount.test.ts` with boundary cases (0%, 100%,
negative → error), runs `npm run test -- discount` → "Tests 7 passed (7)";
shows one case failing when the rounding bug is reintroduced.

**Bad:** creates `test_discount.py` with pytest in a TypeScript repo and
writes "all tests passing" without running anything.

## References

- [references/test-levels.md](references/test-levels.md)
- [references/fixtures-and-doubles.md](references/fixtures-and-doubles.md)
- [references/framework-discovery.md](references/framework-discovery.md)
- `scripts/inventory_tests.py` — counts test files per convention and lists skip/only markers.
