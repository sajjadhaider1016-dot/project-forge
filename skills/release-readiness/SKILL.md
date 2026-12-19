---
name: release-readiness
description: Produces a risk-based release assessment with a READY, NOT_READY or INCONCLUSIVE verdict computed from recorded evidence - requirements completion, build, tests, security findings, migrations, deployment verification, documentation, known defects and unverified areas - never from the agent's belief that work is complete. Use before tagging, releasing, merging a release branch or answering "can we ship this?".
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.1.0"
---

# Release Readiness

## Scope

Go/no-go assessment for a specific version/commit. Does not perform the
release (tagging, publishing, deploying) — those need explicit user action.

## Inputs

- Release candidate identifier (commit/tag/branch) and target environment.
- Requirements/plan for the release.
- Evidence: Forge evidence files (verify, review, scan-secrets, probes) and
  any CI run results the user provides.

## Workflow

1. **Pin the candidate**: record the exact commit (`git rev-parse HEAD`) and
   confirm the working tree is clean; evidence from other commits does not count.
2. **Collect evidence for the candidate**, running what is missing:
   - `forgecheck verify --execute --check test --check build --evidence-out .forge-evidence/verify.json`
   - `forgecheck review --base <last-release-tag> --evidence-out .forge-evidence/review.json`
   - `forgecheck scan secrets --evidence-out .forge-evidence/secrets.json`
   - deployment probes if a staging environment exists (`deployment-engineering`).
3. **Assess each area** in [references/assessment-matrix.md](references/assessment-matrix.md):
   requirements completion, build, tests, security, migrations, deployment
   verification, documentation, known defects, unverified areas. Each area
   gets a state and evidence reference.
4. **Compute the verdict from evidence**:
   `forgecheck report .forge-evidence/*.json --release --require test,build,secrets,review --out RELEASE-ASSESSMENT.md`.
   For a release candidate also require `git-clean` (needs a fresh
   `forgecheck inspect` record) and `package` (`forgecheck verify --execute --check package`).
   Forge returns NOT_READY on any failing check or critical/high finding,
   INCONCLUSIVE when a required area has no conclusive evidence, READY only
   when every required area passed.
5. **Add judgement the tool cannot make** (risk of known defects, rollback
   readiness, migration risk) as clearly labelled agent assessments
   (`forgecheck note <file> --basis assumption|uncertainty --text ...`). Agent notes
   can lower confidence; they can never upgrade INCONCLUSIVE or NOT_READY to READY.
6. **Write the assessment** using [assets/assessment-template.md](assets/assessment-template.md):
   verdict, blockers, gaps, risks, required actions, and who must approve.

## Outputs

`RELEASE-ASSESSMENT.md` with the evidence-based verdict, blocker list,
unverified areas, risks, and next actions; the evidence files it was based on.

## Safety

- **Never output READY because the work "seems done".** READY requires
  executed evidence for every required area on the exact candidate commit.
- Do not tag, publish, merge, push or deploy as part of this skill.
- A verdict is advice; the release decision belongs to the user/release owner.

## Verification

- Verdict matches `forgecheck report --release` output for the same evidence.
- Every blocker and gap references an evidence item or a missing one.
- Evidence timestamps/commit match the candidate.

## Failure handling

| Situation | Response |
|---|---|
| Tests can't run (missing tool/env) | Area = NOT_RUN → verdict INCONCLUSIVE; list how to obtain evidence. |
| Pre-existing failing test | Still a failing check → NOT_READY unless the user explicitly accepts it; record the acceptance as a user-provided note. |
| Evidence from a different commit | Discard; re-run on the candidate. |
| User pressures for READY | Explain the gap; offer INCONCLUSIVE with an explicit risk-acceptance note from the user. |

## Examples

**Good:** "Verdict: NOT_READY. Blockers: verify: check 'test: python -m pytest'
is FAIL (2 failed: test_refund_rounding, test_refund_currency). Gaps: no
deployment verification for staging. Agent assessment (unverified): refund
rounding bug affects EUR only."

**Bad:** "All features are implemented, so the release is READY."

## References

- [references/assessment-matrix.md](references/assessment-matrix.md)
- [assets/assessment-template.md](assets/assessment-template.md)
