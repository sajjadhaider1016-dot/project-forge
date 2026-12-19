# Deployment checklist

## Before (agent can prepare; user authorises)
- [ ] Intended commit/tag and artifact digest recorded
- [ ] Tests/build evidence for that commit (forgecheck report)
- [ ] Required env var names present in target (confirmed by the user/platform UI)
- [ ] Migrations: backward compatible with the currently running version? Order (before/after code)?
- [ ] Feature flags defaults reviewed
- [ ] Rollback plan: previous artifact, data rollback feasibility, who executes
- [ ] Monitoring/alerts and log access ready
- [ ] Change window and stakeholders informed (user's process)

## During (user or authorised operator)
- [ ] Deploy command executed by an authorised person/tool
- [ ] Watch error rate, latency, saturation

## After (agent can verify read-only)
- [ ] DNS resolves to expected targets
- [ ] TLS valid, hostname matches, > 21 days remaining
- [ ] Health endpoint 200 with expected body
- [ ] Served version == intended commit
- [ ] Key user journey smoke-tested (read-only requests)
- [ ] Logs free of new errors
