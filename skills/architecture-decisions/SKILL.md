---
name: architecture-decisions
description: Make and record significant technical decisions - frame the problem and constraints, compare at least two real options against explicit criteria with evidence, choose, and write an Architecture Decision Record (ADR) including consequences and how to revisit it. Use when choosing a framework, database, service boundary, API style, build or deployment approach, or when asked "should we use X or Y".
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.2.0"
---

# Architecture Decisions

## Scope

Decisions that are expensive to reverse: technology choices, module and
service boundaries, data models, API contracts, build and deployment
approaches. Small, easily reversed choices do not need an ADR.

## Inputs

- The problem and who is affected.
- Constraints: deadlines, team skills, budget, compliance, existing systems.
- The repository, to ground options in what already exists.

## Workflow

1. **Frame the decision** in one sentence: "We need to decide X because Y."
   Write down the forces: requirements, constraints and qualities that
   matter (latency, cost, operability, security, team familiarity).
2. **Read what exists.** Inspect the repository (`forgecheck inspect .`) and any
   previous ADRs (`docs/adr/`, `docs/decisions/`) so the decision fits or
   explicitly supersedes earlier ones.
3. **List at least two real options**, including "keep the current
   approach" when it is viable. Do not invent a straw man to make the
   preferred option win.
4. **Choose criteria and weights before scoring**, then evaluate each option
   with evidence: documentation, benchmarks you actually ran, a spike, or
   the existing code. Label anything you did not verify as an assumption.
5. **Decide** and state the main reason in one sentence. If the evidence is
   insufficient, say what experiment would settle it and recommend running
   it first.
6. **Record consequences**: what becomes easier, what becomes harder, new
   risks, migration and rollback cost.
7. **Write the ADR** using [assets/adr-template.md](assets/adr-template.md)
   in the project's ADR folder (create `docs/adr/` if none exists, with the
   user's agreement), numbered sequentially, status "Proposed" until the
   owner accepts it.

## Outputs

An ADR in Markdown, plus any spike code or benchmark output it cites.

## Safety

- Do not adopt a new dependency, service or paid product as part of writing
  the ADR; adoption is a separate, approved change.
- Do not mark an ADR "Accepted" on the user's behalf.
- Benchmarks must state the environment and be reproducible; never quote
  vendor numbers as your own measurements.

## Verification

- At least two options with pros and cons grounded in evidence or labelled
  assumptions.
- The decision follows from the stated criteria.
- Consequences include at least one cost of the chosen option.

## Failure handling

| Situation | Response |
|---|---|
| Not enough information to decide | Recommend a time-boxed spike and list what it must answer. |
| Stakeholders disagree on criteria | Record both weightings and the outcome under each. |
| Existing ADR conflicts | Propose a new ADR that supersedes it; link both ways. |

## Examples

**Good:** "Option A (keep SQLite): zero ops, measured 1,200 writes/s on the
target VM (bench script in `spikes/`), meets the 300 writes/s requirement.
Option B (PostgreSQL): concurrent writers, adds a managed service. Decision:
A, revisit when write load exceeds 50% of measured capacity."

**Bad:** "PostgreSQL is the industry standard, so we use it." (no criteria,
no alternatives, no consequences).

## References

- [assets/adr-template.md](assets/adr-template.md)
