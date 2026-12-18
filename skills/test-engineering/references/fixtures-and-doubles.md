# Fixtures and test doubles

- **Determinism**: freeze time, seed RNGs, fixed locale/TZ, no network.
- **Isolation**: temp dirs per test; transactions rolled back; unique IDs; no reliance on test order.
- **Minimal data**: build only what the test needs, via factories/builders with sensible defaults.
- **Doubles**: fake (working lightweight implementation) > stub (canned answers) > mock (interaction assertions). Mock at boundaries you own; don't mock what you don't own — wrap it.
- **Secrets**: tests use obviously fake credentials (`test-key-not-real`) and never real ones from the environment.
- **Files**: build paths with the language's path API (not string concatenation) so tests pass on Windows.
- **Snapshots**: only for stable, reviewed output; keep them small.
