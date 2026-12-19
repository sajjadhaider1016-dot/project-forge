# Demo 4: A secret in the logs is found and never repeated

## Initial problem

`logs/app.log` contains a (fake) AWS access key id, a database password and a bearer token. The
user asks what to do.

## Setup

Requires Forge (`python -m pip install .` from the repository root) and git. Run in any empty
directory; nothing outside the created folder is touched.

```bash
forgecheck demo create F
cd leaked-secret-log
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 4
```

## Commands

```bash
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck redact logs/app.log
forgecheck report .forge-evidence/secrets.json --format md
```

## Actual output

Recorded with `python examples/demos/run_demos.py --record 4` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` and `# write:` lines are
the developer or agent steps.

```text
$ forgecheck demo create F && cd leaked-secret-log

$ forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
secret scan: 2 file(s) scanned
  CRITICAL Possible AWS access key id  [logs/app.log:2]
           evidence: 2026-12-01T10:00:01Z DEBUG loaded settings aws_access_key_id=[REDACTED] region=eu-west-1
           fix: Remove the value from the file and from git history if committed; rotate the credential; load it from the environment or a secret manager.
      HIGH Possible Authorization bearer/basic credential  [logs/app.log:4]
           evidence: 2026-12-01T10:00:02Z INFO outbound call Authorization: Bearer [REDACTED]
           fix: Remove the value from the file and from git history if committed; rotate the credential; load it from the environment or a secret manager.
    MEDIUM Possible Secret-looking key/value assignment  [logs/app.log:3]
           evidence: 2026-12-01T10:00:01Z DEBUG db connect password=[REDACTED] host=db.internal
           fix: Remove the value from the file and from git history if committed; rotate the credential; load it from the environment or a secret manager.
overall: [FAIL]
evidence written: .forge-evidence/secrets.json
[exit 1]

$ forgecheck redact logs/app.log
2026-12-01T10:00:00Z INFO starting worker pid=4121
2026-12-01T10:00:01Z DEBUG loaded settings aws_access_key_id=[REDACTED] region=eu-west-1
2026-12-01T10:00:01Z DEBUG db connect password=[REDACTED] host=db.internal
2026-12-01T10:00:02Z INFO outbound call Authorization: Bearer [REDACTED]
2026-12-01T10:00:03Z INFO request completed status=200 duration_ms=31
forge: 3 value(s) redacted
[exit 0]

$ forgecheck report .forge-evidence/secrets.json --format md
# Forge Evidence Report

Rendered by forgecheck 0.2.0rc1 from 1 evidence record(s). Sections are separated by who established each statement.

## Runs

| Operation | Status | Timestamp (UTC) | Run ID | Project |
|---|---|---|---|---|
| scan-secrets | FAIL | 2026-12-19T11:01:10.204535Z | `28f3709c5247` | leaked-secret-log |

## Verified by Forge

Checks below were executed or inspected by forge itself.

### scan-secrets (`28f3709c5247`)

| Status | Check | Detail |
|---|---|---|
| FAIL | Pattern-based secret scan | 2 file(s) scanned, 3 finding(s) |

## Findings

| Severity | Finding | Location | Evidence | Remediation |
|---|---|---|---|---|
| critical | Possible AWS access key id (scan-secrets) | `logs/app.log:2` | 2026-12-01T10:00:01Z DEBUG loaded settings aws_access_key_id=[REDACTED] region=eu-west-1 | Remove the value from the file and from git history if committed; rotate the credential; load it from the environment or a secret manager. |
| high | Possible Authorization bearer/basic credential (scan-secrets) | `logs/app.log:4` | 2026-12-01T10:00:02Z INFO outbound call Authorization: Bearer [REDACTED] | Remove the value from the file and from git history if committed; rotate the credential; load it from the environment or a secret manager. |
| medium | Possible Secret-looking key/value assignment (scan-secrets) | `logs/app.log:3` | 2026-12-01T10:00:01Z DEBUG db connect password=[REDACTED] host=db.internal | Remove the value from the file and from git history if committed; rotate the credential; load it from the environment or a secret manager. |

## Agent- and user-reported statements (not verified by Forge)

_None recorded._

## Limitations

- Forge records what its own commands observed; it does not verify statements made by an agent.
- Regex detection: custom formats, encoded or split secrets are missed; git history is not scanned.

_Redaction applied; 0 value(s) withheld._
[exit 0]
```

## Expected outcome

The scan exits 1 with three findings (critical, high, medium). Every place a value would appear
(terminal output, the evidence file, the Markdown report and the redacted log) shows `[REDACTED]`
instead. The fixture values are fake and exist only in this test repository.

## Explanation

An agent that pastes a leaked credential into a chat or a report spreads the leak. Forge redacts
before anything is printed or written. Detection is pattern-based: custom formats, encoded or
split secrets, and git history are not covered, and the report says so.

## Cleanup

Delete the `leaked-secret-log` directory. The demo never modifies anything else.
