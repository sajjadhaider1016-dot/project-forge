---
name: ci-cd-engineering
description: Inspects and repairs CI/CD pipelines across providers (GitHub Actions, GitLab CI, Azure Pipelines, CircleCI, Jenkins, Bitbucket and others) - build stages, test execution, dependency installation, caching, secret handling, artifacts, deployment conditions and failure logs. Use when CI fails, when creating or changing pipeline configuration, or when auditing pipeline security and reliability.
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.1.0"
---

# CI/CD Engineering

## Scope

Pipeline configuration and CI failure diagnosis. Provider-neutral: detect
which system(s) the repository uses; never assume GitHub Actions.

## Inputs

- Pipeline files (found by `forgecheck inspect` → `ci`, or `python scripts/ci_inventory.py .`).
- Failure logs (pasted by the user or downloaded by them) and the commit/branch.

## Workflow

1. **Identify providers and pipeline files** with `python scripts/ci_inventory.py .`.
   It also lists jobs/stages and flags risky patterns.
2. **Map the pipeline**: triggers, stages/jobs, runner images and OS matrix,
   dependency install steps, caches (keys!), test commands, artifacts,
   deployment jobs and their conditions (branches, tags, manual approvals,
   environments). Provider specifics: [references/provider-adapters.md](references/provider-adapters.md).
3. **For a failure**: redact the log (`forgecheck redact log.txt`), find the
   *first* failing step and first error line, classify it
   ([references/failure-triage.md](references/failure-triage.md)): code/test
   failure, environment/toolchain drift, dependency resolution, cache
   corruption, flaky test, permissions/secrets, infrastructure/timeouts.
4. **Reproduce locally** with the same command the pipeline runs
   (`forgecheck verify --cmd -- <argv>`), matching runtime versions where possible.
   Note differences you cannot replicate (OS, services, secrets).
5. **Fix at the cause**: pin toolchain versions, correct cache keys (include
   lockfile hash), fix the test, add missing service containers. Do not mask
   failures (`continue-on-error`, `|| true`, `allow_failure`) without the
   user's explicit agreement.
6. **Harden** with [references/pipeline-security.md](references/pipeline-security.md):
   least-privilege tokens, pinned third-party actions/images, no secrets in
   logs, untrusted-PR isolation, protected deployment environments.
7. **Validate config** with the provider's linter if available locally
   (e.g. `actionlint`, `gitlab-ci-lint` via API is network → ask) and explain
   what can only be verified by running the pipeline.

## Outputs

Pipeline map, failure diagnosis with evidence, configuration diff, and a list
of what must be confirmed by a real pipeline run.

## Safety

- Do not push branches, re-run pipelines, change repository/organisation
  settings or secrets, or trigger deployments without explicit authorisation.
- Never print secret values from logs or settings; refer to secrets by name.
- Changes to deployment jobs need the same care as production changes:
  explain the effect and ask before enabling automatic deploys.

## Verification

- The failing step and error line are quoted (redacted) with the log source.
- A local reproduction result is recorded, or its impossibility is explained.
- Config changes are syntax-checked locally where a tool exists; otherwise
  the report says "unverified until the pipeline runs".
- Claims that CI is fixed cite a pipeline run the user/system executed.

## Failure handling

| Situation | Response |
|---|---|
| Can't access logs | Ask the user for the log or run URL; do not guess from the config alone. |
| Failure only in CI (not locally) | Compare environments (OS, versions, env names, services, parallelism); list hypotheses. |
| Flaky test in CI | Quantify across runs; fix the test cause; quarantine only with agreement. |
| Provider not recognised | Describe the file found and ask; don't rewrite it into another provider's format. |

## Examples

**Good diagnosis:** "Job `test (windows-latest)` fails at `pytest`:
`FileNotFoundError: 'data/fixtures/a.json'` — tests build paths with `'/'`
string concatenation (tests/conftest.py:14). Reproduced on Windows? Not
possible here (Linux only) — unverified. Fix uses `pathlib`. Needs a CI run to
confirm."

**Bad:** adding `continue-on-error: true` to the test job.

## References

- [references/provider-adapters.md](references/provider-adapters.md)
- [references/failure-triage.md](references/failure-triage.md)
- [references/pipeline-security.md](references/pipeline-security.md)
- `scripts/ci_inventory.py` — provider detection, job listing, risk flags.
