# Incident timeline

All times UTC. Reference clock: <source>. Known skew: <none | +Ns on host X>.

| Time (UTC) | Source (file:line, commit, dashboard) | Event | Fact or hypothesis |
|---|---|---|---|
| 14:00:03 | git log a1b2c3 | Deploy of release 2.3.1 | fact |
| 14:02:11 | app.log:5521 | First `TimeoutError` in payments client | fact |
| 14:05:40 | alerting | Error-rate alert fired | fact |
| 14:31:00 | deploy log | Rollback to 2.3.0 | fact |
| 14:31:20 | app.log:9012 | Errors stop | fact |

Gaps: <periods or systems with no evidence>.
