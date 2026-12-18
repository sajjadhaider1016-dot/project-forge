# Flaky failure patterns

| Pattern | Signals | Diagnosis |
|---|---|---|
| Test order dependence | Passes alone, fails in suite | Run in random/reverse order; look for shared globals, DB rows, temp files |
| Timing / async | Timeouts, "element not found", sleeps in tests | Replace sleeps with condition waits; check event loop / await |
| Time and dates | Fails near midnight/month end/DST, or in another TZ | Freeze time; set TZ explicitly |
| Randomness | Different data each run | Seed RNG; log the seed on failure |
| Network | DNS/HTTP errors, rate limits | Mock external calls; never depend on public internet in unit tests |
| Resource leaks | Fails after many tests | File handles, ports, threads not closed |
| Platform | Fails only on Windows/macOS | Path separators, line endings, case sensitivity, file locking |
| Concurrency | Data races, deadlocks | Run with stress/repeat; add tracing of lock order |

Quantify: run N times (`scripts/repro.py --runs N`) and report "failed k/N".
A test that fails 1/20 is not fixed by passing once.
