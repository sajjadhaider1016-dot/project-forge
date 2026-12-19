---
name: incident-investigation
description: Investigate a production or staging incident from evidence - establish impact and a timeline from logs, deploys and changes, separate trigger from root cause, propose mitigation with explicit authorization, and write a blameless post-incident report. Use when something is broken or degraded for users, after an outage or alert, or when asked for a postmortem.
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.2.0"
---

# Incident Investigation

## Scope

Understanding what happened during an incident, why, and what to change. The
skill is read-only towards production: mitigation steps (rollback, restart,
feature flag, scaling) are proposed and only executed by the people
authorised to do so.

## Inputs

- Symptom and impact as reported (who, what, since when).
- Access the user grants: log files or exports, deploy history, dashboards,
  the repository and its git history.

## Workflow

1. **Stabilise first, investigate second.** If users are still affected, say
   so and propose the fastest safe mitigation (usually rolling back the last
   change). Do not execute it without explicit authorization.
2. **State the impact** with evidence: affected endpoints/features, error
   rates or counts, start and end times (UTC), and what is still unknown.
3. **Build a timeline.** Merge timestamped evidence into one ordered list:
   `python scripts/log_timeline.py --since T1 --until T2 LOGFILES...` extracts
   and sorts lines with ISO-8601 timestamps and masks obvious secrets. Add
   deploys (`git log --since --until`), config changes and alerts. Use
   [references/timeline-template.md](references/timeline-template.md).
4. **Find the first anomaly**, not the loudest one. The earliest error or
   change in the timeline usually points closer to the trigger than the
   alert that paged.
5. **Correlate with changes.** For each change near the start time, predict
   what failure it would cause and check whether the evidence matches.
   Correlation in time is a hypothesis, not proof.
6. **Separate trigger, root cause and contributing factors.** The trigger is
   what started it (a deploy, a traffic spike); the root cause is the
   condition that let it hurt users (no input validation, a missing
   timeout); contributing factors made it worse or slower to detect.
7. **Reproduce safely** if possible: in a local or staging copy, never by
   replaying traffic against production.
8. **Write the report** with [references/postmortem-template.md](references/postmortem-template.md):
   blameless, evidence-cited, with action items that each have an owner and
   prevent recurrence or reduce detection time.

## Outputs

An incident timeline, a post-incident report with evidence references, and
proposed (not executed) mitigations and follow-ups.

## Safety

- No production changes, restarts, rollbacks, data fixes or traffic replays
  without explicit authorization from the person responsible.
- Logs contain personal data and secrets: quote only what is needed, redact
  values (`forgecheck redact` or the script's masking), and never paste raw logs
  into external services.
- Blameless: describe systems and decisions, not people's failings.

## Verification

- Every timeline entry cites its source (file:line, commit, dashboard).
- The root-cause claim names the evidence that supports it and the
  evidence that would refute it; untested parts are labelled hypotheses.
- Mitigation results are verified with a health check or metric, not
  assumed (`forgecheck probe http` for HTTP endpoints).

## Failure handling

| Situation | Response |
|---|---|
| Logs missing or rotated | Say which period has no evidence; do not fill it with assumptions. |
| Clock skew between sources | Note the offset and the source used as reference time. |
| Several plausible causes | Keep competing hypotheses in the report with what would decide between them. |
| Asked to "just fix prod" | Propose the change and the rollback plan; wait for authorization. |

## Examples

**Good:** "First error 14:02:11Z `TimeoutError` in `payments/client.py:88`
(app.log:5521), 3 minutes after deploy `a1b2c3` raised the pool size default
to 0 (`config.py:12`). Hypothesis supported by: errors stop at 14:31Z
rollback. Not yet verified: whether the staging config hides the issue."

**Bad:** "It was probably the database. Restarted it." (no evidence, an
unauthorised production action).

## References

- [references/timeline-template.md](references/timeline-template.md)
- [references/postmortem-template.md](references/postmortem-template.md)
- `scripts/log_timeline.py` - merge and sort timestamped log lines with secret masking.
