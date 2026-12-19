# Skill Contribution Guide

Forge accepts new skills when they demonstrably change agent behaviour for the better and can be
checked. Size of the collection is not a goal: a smaller set of reliable skills is worth more
than a large set of untested ones. How to write the skill itself is in
[SKILL-AUTHORING.md](SKILL-AUTHORING.md); this page is the **acceptance process**.

## The eight steps

| # | Step | What you provide | Reviewer checks |
|---|---|---|---|
| 1 | **Problem definition** | A [skill proposal](https://github.com/sajjadhaider1016-dot/project-forge/issues/new?template=skill_proposal.yml) describing what agents get wrong | The problem is real, recurring and not covered by an existing skill |
| 2 | **Evidence of usefulness** | Examples: transcripts, incidents, review comments | Evidence is concrete; not hypothetical |
| 3 | **Implementation** | `skills/<name>/` from the [template](../templates/skill/) | Procedure is specific; progressive disclosure; no copied text |
| 4 | **Validation** | `forgecheck skills validate --strict` output | Passes, no warnings left unexplained |
| 5 | **Security review** | A note on what the skill lets an agent do | No instruction to run destructive, publishing or network actions without authorisation; no injection patterns; scripts are stdlib-only and safe |
| 6 | **Evaluation** | A fixture + scenario with deterministic checks and a rubric; ideally one recorded real-agent transcript | `forgecheck eval run --scenario <id>` passes; rubric catches a known-bad transcript |
| 7 | **Documentation** | README skills table row, CHANGELOG entry, references | Commands in docs exist (`python scripts/check_cli_docs.py`) |
| 8 | **Merge** | — | Two maintainer approvals for a new skill, one for changes to existing skills |

## Reasons a skill is declined

- It duplicates an existing Forge skill or a well-known public one without a clear improvement.
- It is a prompt or persona rather than a procedure ("you are an expert…").
- It cannot be evaluated, even partially.
- It instructs agents to take irreversible actions without asking.
- It depends on a paid service or a specific vendor's agent.

## Changing an existing skill

Smaller process: explain the behaviour problem, make the change, keep strict validation passing,
and update or add a scenario that would have caught the problem.
