# Review dimensions and questions

**Correctness** — Does it implement the requirement? Off-by-one, null/empty, units, time zones, integer overflow, floating point money, wrong operator precedence, unhandled enum values.

**Regressions** — Changed signatures/defaults; callers not updated (search for usages); removed behaviour; changed error types; feature flags default.

**Security** — Input validation; injection (SQL, shell, template, path, header); authN/authZ on every new route; IDOR (object ownership checks); secrets in code/logs; unsafe deserialization; SSRF on URL inputs; CSRF for state-changing browser requests; crypto misuse.

**Data integrity** — Transactions around multi-step writes; idempotency; migrations reversible; concurrent updates (lost update); validation before persistence; cascade deletes.

**Error handling** — Swallowed exceptions; leaked stack traces; retries without backoff/limits; timeouts on I/O; resource cleanup.

**Performance** — N+1 queries; unbounded loops/memory; missing pagination; sync I/O on hot paths; cache invalidation. Only flag with a plausible scale argument.

**Maintainability** — Duplication of existing helpers; misleading names; dead code; complexity; comments that contradict code.

**Compatibility** — Public API/CLI/config/schema changes; supported runtime versions; OS differences (paths, line endings); browser support.

**Tests** — New behaviour covered? Negative cases? Tests assert behaviour rather than implementation? Any tests deleted/skipped?
