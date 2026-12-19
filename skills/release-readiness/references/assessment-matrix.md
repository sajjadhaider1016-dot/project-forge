# Release assessment matrix

| Area | Evidence that counts | READY needs | NOT_READY when | INCONCLUSIVE when |
|---|---|---|---|---|
| Requirements | Traceability table: each requirement → passing test or verified manual check | All in-scope requirements verified | A must-have requirement failed | Any requirement unverified |
| Build | `forgecheck verify --check build` PASS on candidate; CI build run | PASS | FAIL/ERROR | NOT_RUN |
| Tests | `forgecheck verify --check test` with parsed counts; CI test run | PASS with >0 tests | any failure (incl. pre-existing, unless explicitly accepted) | not run / unparseable / 0 tests |
| Security | `forgecheck scan secrets`, `forgecheck review`, dependency audit output | No critical/high findings | critical/high open | scans not run |
| Migrations | Migration tested on a copy; rollback steps | Tested + reversible or accepted | Destructive without backup/plan | Untested |
| Deployment | Staging probes (health, TLS, version) | PASS on staging | FAIL | not checked |
| Documentation | Changelog entry; docs updated for behaviour changes; examples verified | Present | Docs describe removed/changed behaviour incorrectly | Not reviewed |
| Known defects | Issue list with severity | None release-blocking | Release-blocking defect open | Triage incomplete |
| Unverified areas | Explicit list | Accepted by owner (note) | — | Not accepted |

Forge computes the build/tests/security part mechanically (`forgecheck report --release`). The other rows are agent/human judgement and must be labelled as such.
