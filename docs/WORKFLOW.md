# Engineering Workflow Guide

How the skills and the CLI fit together on a real task, and how to choose the stages a task needs.
Forge never runs this workflow on its own: an agent or a person chooses each step, and every
step that executes code needs `--execute`.

## The full workflow

| # | Stage | Skill | Forge command | Evidence |
|---|---|---|---|---|
| 1 | Discover the repository | project-discovery | `forgecheck inspect --evidence-out .forge/inspect.json` | Repository map with provenance |
| 2 | Understand the request | requirements-engineering | — | Acceptance criteria (in the plan) |
| 3 | Plan | implementation-planning, architecture-decisions | — | Plan, ADR for significant choices |
| 4 | Establish a baseline | software-development | `forgecheck verify --execute --check test` | Which failures already exist |
| 5 | Implement | software-development | — | — |
| 6 | Focused tests | test-engineering | `forgecheck verify --cmd -- python -m pytest tests/test_x.py` | One check |
| 7 | Debug failures | systematic-debugging | same as 6, repeated | Failing then passing check |
| 8 | Full verification | test-engineering | `forgecheck verify --execute --baseline HEAD --evidence-out .forge/verify.json` | New versus pre-existing failures |
| 9 | Review | code-review | `forgecheck review --evidence-out .forge/review.json` | Findings with impact and remediation |
| 10 | Security | security-engineering, dependency-review | `forgecheck scan secrets . --evidence-out .forge/secrets.json` | Secret findings (values never stored) |
| 11 | Record the agent's own conclusions | any | `forgecheck note .forge/verify.json --source agent --basis assumption --text "…"` | Labelled, never counted |
| 12 | Release decision | release-readiness | `forgecheck report .forge/*.json --release` | READY, NOT_READY or INCONCLUSIVE with reasons |
| 13 | Deploy (only when asked) | deployment-engineering | the project's own deploy command, run by a person | — |
| 14 | Verify the deployment | deployment-engineering | `forgecheck probe http URL --expect-status 200 --contains ok` | Probe result |

## Choose the stages the task needs

| Task | Stages | Release requirements (`--require`) |
|---|---|---|
| Documentation only | 1, 9, 10, 12 | `secrets,review` |
| Small bug fix | 1, 4–9, 12 | `test,regression,review` |
| Feature | 1–12 | `test,regression,lint,typecheck,secrets,review` |
| Dependency upgrade | 1, 4, 8, 10 (dependency-review), 12 | `test,regression,audit,secrets` |
| Release | 1, 8–12 | set once in `forge.toml`, add `git-clean,package` |
| Production incident | incident-investigation first, then 4–9 | `test,regression` |

Skip stages, never verification: a smaller task runs fewer checks, but the release verdict still
shows every required check that did not run as a gap.

## Deployment claims are five separate facts

An agent saying "deployed" can mean any of these. Record and report them separately:

| Fact | How to establish it |
|---|---|
| Deployment requested | The user asked for it in so many words |
| Deployment command executed | The person ran it; Forge refuses deploy commands itself |
| Provider accepted it | The provider's response or dashboard, quoted, not summarised |
| Public endpoint reachable | `forgecheck probe dns HOST`, `forgecheck probe tls HOST`, `forgecheck probe http URL` |
| Application healthy | `forgecheck probe http URL/health --expect-status 200 --contains "ok"`, plus `--expect-header` for required headers and `--expect-final-url` for redirects |

A command that returned exit code 0 establishes only the second fact.

## What Forge will not do in this workflow

Push, merge, publish, deploy, delete, install dependencies without `--allow-install`, or run
repository scripts without `--allow-repo-scripts`.
