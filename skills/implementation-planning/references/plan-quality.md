# Plan quality guide

## Step sizing
- One step ≈ one commit ≈ one reviewable idea (typically < 200 changed lines).
- A step must leave tests passing (or the known-failing set unchanged).
- Mechanical refactors go in their own step, before behaviour changes.

## Ordering heuristics
1. Investigation/confirmation steps for unknown locations.
2. Characterisation tests for existing behaviour you will touch.
3. Data model / interface changes (backwards compatible first).
4. Behaviour changes with their tests.
5. Wiring (routes, CLI flags, UI).
6. Documentation, changelog.
7. Clean-up of compatibility shims (often a later release).

## Traceability table
| Requirement | Acceptance criterion | Test | Step |
|---|---|---|---|

## Risk patterns to look for
- Shared mutable state, caches, singletons.
- Serialization formats read by other services or stored on disk.
- Concurrency: retries, idempotency, ordering.
- Time zones, locales, encodings, path separators (Windows).
- Feature interactions behind flags.

## Migration and rollback template
- Forward: expand (add nullable column / new field) → deploy code that writes both → backfill → switch reads → contract.
- Rollback: what code version is safe to roll back to at each stage; is the backfill reversible; data written by the new version that the old version cannot read.
