# Evidence-backed release checks

"Is it ready to ship?" should have an answer you can audit. Forge computes a release verdict
only from checks it recorded itself:

| Verdict | Meaning | Exit code |
|---|---|---|
| `READY` | Every required check has `PASS` evidence and nothing blocks | 0 |
| `NOT_READY` | A required check failed or errored, or a finding at the blocking severity exists | 1 |
| `INCONCLUSIVE` | Nothing failed, but at least one requirement has no conclusive evidence | 4 |

## 1. Collect evidence

```bash
forgecheck verify . --execute --baseline main --evidence-out .forge-evidence/verify.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck review . --base main --evidence-out .forge-evidence/review.json
```

Each file is a schema-validated JSON record (`forgecheck validate FILE` checks it), with secrets
redacted before writing.

## 2. Decide what "ready" means for your project

```toml
# forge.toml
[release]
require = ["test", "lint", "regression", "secrets", "review"]
block_on = "high"
```

`regression` is satisfied by `--baseline`: it is `PASS` only when no test fails that passed on
the base. Without configuration the requirements are `test`, `secrets` and `review`. Details:
[CONFIGURATION.md](../CONFIGURATION.md).

## 3. Compute the verdict

```bash
forgecheck report .forge-evidence --release
```

The report starts with the verdict, the policy it used and where that policy came from, the state
of each requirement, the blockers and the gaps. A gap is never filled with an assumption: if the
lint step never ran, `lint` is `NOT_RUN` and the verdict is `INCONCLUSIVE`, even if an agent wrote
"lint is clean" with `forgecheck note`.

## 4. Gate in CI

```bash
forgecheck report .forge-evidence --release --format junit --out forge-junit.xml
forgecheck report .forge-evidence --release   # exit code: 0 READY, 1 NOT_READY, 4 INCONCLUSIVE
```

Or use the GitHub Action, which does all of the above and fails the job on `NOT_READY`:
[CI-INTEGRATION.md](../CI-INTEGRATION.md).

## What the verdict is not

It is a risk assessment from the checks you configured, not a guarantee. A `READY` project can
still have bugs your tests do not cover and vulnerabilities a pattern scanner cannot see.
