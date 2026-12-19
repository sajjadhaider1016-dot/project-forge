# Evidence Schema Reference

Every Forge command that can write evidence (`--evidence-out FILE`) produces one JSON record that
validates against `forge.evidence` 1.0 (`src/forge/data/schemas/evidence-1.0.json`). Validate any
file with `forgecheck validate FILE --kind evidence`. Records are written atomically (temporary file,
then rename) and redacted before they touch disk.

## Top-level fields

| Field | Meaning |
|---|---|
| `schema`, `schema_version` | Always `forge.evidence` and `1.0` for this format |
| `run_id` | Unique identifier of this record |
| `timestamp` | UTC time the record was created |
| `project` | Name and a stable id (from the git root commit when available) |
| `operation` | The command that produced it: `inspect`, `verify`, `review`, `scan-secrets`, `probe-http`, … |
| `tool` | Forge version and the execution policy in force |
| `environment` | OS, Python version, working directory |
| `inspected_files` | Files read to produce the result |
| `actions` | What Forge did, each with a kind: `read`, `execute`, `network`, `write`, `plan` |
| `commands` | Commands planned or run: argv, provenance (`tool-convention` or `repository-script`), exit code, duration, bounded output |
| `checks` | One entry per verification, each with `kind` and one of the five states |
| `tests` | Parsed test counts and failing test names, when the output could be parsed |
| `findings` | Review and scan findings: severity, file, line, redacted evidence, detail with impact, remediation, confidence |
| `claims` | Statements, each labelled with a `basis` and a `source` (see below) |
| `warnings`, `errors` | Problems Forge met; any error blocks a release |
| `status` | The record's overall state (worst check wins) |
| `limitations` | What this record cannot show |
| `data` | Operation-specific facts, for example the repository map from `inspect` |
| `redaction` | Whether redaction ran and how many values it replaced |

## The five states

| State | Meaning |
|---|---|
| `PASS` | Ran and succeeded with evidence of what ran (for tests: a parsed, non-zero count) |
| `FAIL` | Ran and failed |
| `INCONCLUSIVE` | Ran, but the result proves nothing: zero tests collected, unparseable output, a timeout that could be the network |
| `NOT_RUN` | Planned or required but not executed. Never counted as a pass |
| `ERROR` | The check itself could not work: missing tool, blocked by policy, crash |

## Who said what

`claims[].source` separates the four kinds of statement the product promise depends on:

| Kind of statement | How it is recorded | Counts toward a release verdict? |
|---|---|---|
| Tool-verified fact | `checks`, `tests`, `findings`, and claims with `source: forge` | Yes |
| Agent-reported statement | `forgecheck note --source agent` | No |
| Human-reported statement | `forgecheck note --source user` | No |
| Unverified assumption | any claim with `basis: assumption` or `hypothesis` | No |

Reports render these in separate sections, so an agent's "all tests pass" can never appear next to
Forge's own result without its label.

## Stability

Fields are only added in a new schema version. Tools that read evidence should check
`schema_version` and ignore records they do not understand.
