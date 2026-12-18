# CI failure triage

1. Find the **first** failing step (later failures are often consequences).
2. Classify:

| Class | Signals | Typical fix |
|---|---|---|
| Code/test failure | Assertion errors, compile errors | Debug locally (systematic-debugging) |
| Toolchain drift | Works locally; CI image updated; "unsupported version" | Pin runtime/tool versions |
| Dependency resolution | 404/ETARGET/conflicts; lockfile ignored | Commit lockfile; use frozen installs (`npm ci`, `pip install -r` with hashes) |
| Cache corruption/staleness | Fails after cache restore; passes with cache cleared | Key caches on lockfile hash + OS + tool version |
| Flaky test | Same commit passes on rerun | Quantify; fix timing/order/network dependence |
| Secrets/permissions | 401/403, "resource not accessible by integration" | Correct token scopes; secrets not available to fork PRs by design |
| Infrastructure | Runner lost, OOM, timeouts, disk full | Resource limits, splitting, retry policy for infra only |
| Platform-specific | Fails only on one OS in the matrix | Paths, line endings, shell differences |

3. Record: run id/URL, job, step, first error line (redacted), classification, evidence.
