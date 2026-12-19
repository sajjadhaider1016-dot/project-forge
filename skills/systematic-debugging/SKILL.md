---
name: systematic-debugging
description: Evidence-driven debugging procedure - reproduce, capture the exact error, establish a baseline, trace the failure path, test competing hypotheses, fix the root cause minimally, add a regression test and verify. Use when a build, test, command or runtime behaviour fails or misbehaves, including CI failures and intermittent (flaky) errors, before changing any code.
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.1.0"
---

# Systematic Debugging

## Scope

Finding and fixing the cause of a specific failure. No speculative code
changes before the cause is supported by evidence.

## Inputs

- Symptom description, error output, failing command, or CI log.
- Environment facts (OS, runtime versions) and git state.

## Workflow

1. **Reproduce.** Run the failing command yourself and capture exit code and
   output. Use `python scripts/repro.py --runs 3 -- <argv...>` to check
   whether it fails consistently (flaky vs deterministic). If you cannot
   reproduce, stop and gather more information; do not guess-fix.
2. **Capture the actual error**: the first failing assertion/exception, full
   message, and stack frames in project code. Quote it exactly (redacted).
3. **Establish a baseline**: does it fail on the default branch / last good
   commit / clean checkout? Record what differs (diff, dependency lockfile,
   environment variables by name, tool versions).
4. **Trace the failure path** from the entry point to the failing line by
   reading code. Cite `file:line` for each hop.
5. **Form competing hypotheses** (at least two when the cause is not obvious).
   For each, write the prediction that would confirm or refute it. Use
   [references/hypothesis-log.md](references/hypothesis-log.md).
6. **Test hypotheses with the cheapest discriminating experiment**: add a
   temporary log line, run a narrower test, inspect a value, bisect commits.
   Record results. Remove temporary instrumentation afterwards.
7. **Identify the root cause** and explain the causal chain from cause to
   symptom. Distinguish the root cause from triggers and contributing factors.
8. **Make the smallest appropriate fix** at the root cause, not at the
   symptom (no blanket try/except, no retries masking a bug, no skipped tests).
9. **Add a regression test** that fails before the fix and passes after
   (run it both ways and record both results).
10. **Verify**: rerun the original reproduction and the related test suite
    (`forgecheck verify --execute --check test`). Compare with the baseline.
11. **Report** root cause, evidence, fix, verification, and remaining
    uncertainty (e.g. "could not reproduce on Windows").

## Outputs

A debugging report ([references/report-template.md](references/report-template.md)),
the fix, the regression test, and evidence files when Forge is used.

## Safety

- Investigation is read-mostly: no `git reset`, `git clean`, `git checkout --`
  or stash of user changes to "get a clean state"; use a separate worktree or
  ask.
- Never disable tests, lower assertions or catch-all exceptions to make a
  failure disappear.
- Do not attach debuggers to or restart production services without
  explicit authorisation.
- Error logs can contain secrets: redact before quoting (`forgecheck redact`).

## Verification

- Reproduction recorded before the fix (command, exit code, error).
- Regression test shown failing without the fix and passing with it.
- Original reproduction passes after the fix.
- No new failures relative to the baseline.

## Failure handling

| Situation | Response |
|---|---|
| Cannot reproduce | Report NOT reproduced; list what was tried; ask for environment details or logs. Do not ship a speculative fix as "the fix". |
| Intermittent failure | Run repeatedly (`scripts/repro.py --runs 10`), record failure rate, look for ordering, timing, shared state, network. See [references/flaky-patterns.md](references/flaky-patterns.md). |
| Root cause in a dependency | Pin or work around with a comment linking the upstream issue; report it. |
| Several independent bugs | Fix and verify one at a time. |
| Hypotheses exhausted | Say so, summarise evidence, propose next diagnostics. |

## Examples

**Symptom:** `ImportError: cannot import name 'parse_date' from app.utils`.

**Good trace:** reproduce (`python -m pytest tests/test_api.py` → exit 2),
`git log -S parse_date` shows it was renamed to `parse_iso_date` in commit
abc123; hypothesis A (rename) predicts no definition exists — confirmed by
search; hypothesis B (circular import) predicts the name exists — refuted.
Fix: update the two call sites; regression: import test. Verified: 0 failures.

**Bad:** adding `try: from app.utils import parse_date except ImportError: parse_date = None`.

## References

- [references/hypothesis-log.md](references/hypothesis-log.md)
- [references/flaky-patterns.md](references/flaky-patterns.md)
- [references/report-template.md](references/report-template.md)
- `scripts/repro.py` — run a command N times and summarise exit codes and output fingerprints.
