# Demos

Seven reproducible, end-to-end demonstrations. Each one uses a bundled practice repository
(`forgecheck demo create`), runs real Forge commands and shows their actual recorded output.

| Demo | Shows | Verdict |
|---|---|---|
| [1. Debugging](1-debugging/) | Reproduce → root cause → minimal fix → regression test → evidence | `READY` |
| [2. Test verification](2-test-verification/) | Telling a new regression from a pre-existing failure (`--baseline`) | regression `FAIL`, then `PASS` |
| [3. Code review](3-code-review/) | Findings with severity, `file:line`, evidence and remediation | `FAIL` (exit 1) |
| [4. Security](4-security-redaction/) | A leaked secret is reported but never repeated | `FAIL`, values `[REDACTED]` |
| [5. Release readiness](5-release-readiness/) | No evidence → `INCONCLUSIVE`, not "done" | `INCONCLUSIVE` |
| [6. Discovery](6-discovery/) | Frameworks from manifests, not folder names; no invented commands | `NOT_RUN` (exit 4) |
| [7. False success claim](7-false-success-claim/) | A skipped failing test is not "fixed"; agent claims stay unverified | `INCONCLUSIVE` |

Run all of them and check every exit code:

```bash
python examples/demos/run_demos.py
```

The CI documentation workflow runs this script on every push, so the demos cannot silently drift
from the real CLI. Outputs are re-recorded with `--record`.
