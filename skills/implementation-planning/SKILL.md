---
name: implementation-planning
description: Produces a small, ordered implementation plan that names exact files and functions, the test for each change, verification commands, risks, migration and rollback steps, and tracks task status as work proceeds. Use after requirements are clear and before writing code for any change touching more than one file, or when the user asks for a plan.
license: Apache-2.0
metadata:
  author: Sajjad Haider
  version: "0.1.0"
---

# Implementation Planning

## Scope

Converts agreed requirements into executable steps. Each step is small
enough to implement and verify independently. Does not write production
code.

## Inputs

- Requirements with acceptance criteria (from `requirements-engineering` or the user).
- Discovery facts: architecture, conventions, test and build commands
  (from `project-discovery` / `forgecheck inspect --json`).

## Workflow

1. **Locate the change surface.** Read the code paths involved and list exact
   files, functions and data structures with `file:line` citations. If a
   location is a guess, mark it "to confirm" and add a step to confirm it.
2. **Choose the approach that fits existing conventions.** Note alternatives
   considered and why they were rejected (one line each).
3. **Slice the work** into steps that each leave the system working:
   prefer *test → change → verify* per step. Order by dependency; put risky
   or uncertain steps early.
4. **Specify tests per step**: name the test file and the cases (happy,
   boundary, negative, regression). Map each requirement/AC to at least one
   test. See [references/plan-quality.md](references/plan-quality.md).
5. **Specify verification commands** using commands that exist in this
   repository (from discovery), e.g. `forgecheck verify --execute --check test`
   or the project's own test command with a narrowed selector.
6. **Identify risks and dependencies**: new packages (justify each), external
   services, feature flags, ordering constraints with other teams.
7. **Plan migration and rollback** for any persistent change (schema, data
   format, config): forward steps, compatibility window, and how to undo.
8. **Record status** in the plan using `[ ]`, `[~]` (in progress), `[x]`
   (done *and verified*), `[!]` (blocked, with reason). Update it as you work.

## Outputs

A plan document from [assets/plan-template.md](assets/plan-template.md):
goal, approach, ordered steps (files, change, tests, verification command,
status), requirement-to-test traceability, risks, migration/rollback,
open questions.

## Safety

- Plans must not include pushing, publishing, deploying or migrating
  production data as automatic steps. Mark such steps "requires explicit user
  authorisation" and leave them for the user.
- Preserve uncommitted user changes: if the plan touches a file with local
  modifications, say so and plan around them.
- Never plan to delete or skip failing tests to make a build green.

## Verification

- No step is vague ("implement backend", "fix bugs"): each names files and an
  observable outcome.
- Every requirement maps to at least one test; every step has a verification
  command.
- A step is marked `[x]` only after its verification command was run and
  passed in this session (cite the run).
- Rollback exists for every persistent change.

## Failure handling

| Situation | Response |
|---|---|
| Unknown code location | Add an explicit investigation step; do not guess a file. |
| Step fails verification | Mark `[!]`, record the failing output, re-plan the step; do not proceed as if done. |
| Plan grows past ~10 steps | Split into milestones; deliver the first milestone end-to-end. |
| A required tool is missing | Note it; do not install unknown dependencies without the user's consent. |

## Examples

**Bad step:** "3. Update the backend to support export."

**Good step:**
```
3. [ ] Add `export_csv(report_id, user)` in src/reports/service.py (next to `render_report`, service.py:88)
   - Reuse `ReportQuery` (query.py:40); stream rows with csv.writer; escape leading =+-@ (R1/AC3)
   - Tests: tests/reports/test_export.py::test_export_header_and_rows, ::test_export_forbidden_without_permission,
     ::test_export_escapes_formula_cells
   - Verify: python -m pytest tests/reports/test_export.py -q
```

## References

- [references/plan-quality.md](references/plan-quality.md) — step sizing, traceability, risk patterns.
- [assets/plan-template.md](assets/plan-template.md)
