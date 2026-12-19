# Skill Authoring Guide

How to create, validate and evaluate a new Forge skill. Forge skills follow the open
[Agent Skills specification](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx)
and add a few stricter rules so that every skill is checkable.

## 1. Decide whether it should be a skill

A good skill is a **procedure** an agent would otherwise get wrong: a sequence of steps, decision
points, evidence to collect and things never to do. Facts the agent already knows, a single
command, or project-specific instructions (which belong in the project's `AGENTS.md` / `CLAUDE.md`)
are not skills.

## 2. Layout

```
skills/<name>/
  SKILL.md              # required; short (< 500 lines, ideally < 200)
  references/*.md       # detail loaded only when the workflow points to it
  scripts/*.py          # optional; stdlib-only, deterministic, documented
  assets/*              # optional templates
```

References are linked one level deep from `SKILL.md` (`references/x.md`), never from other
references.

## 3. Frontmatter

```yaml
---
name: my-skill                 # 1–64 chars, lowercase letters, digits, single hyphens; = directory name
description: What it does and when to use it, in one paragraph of at most 1024 characters. Use when ...
license: Apache-2.0
metadata:
  author: your-name
  version: "0.1.0"
---
```

Strict mode rejects any other top-level field. Forge's frontmatter parser accepts a safe YAML
subset (scalars, quoted strings, folded/literal blocks, one level of mapping); anchors, tags and
flow collections are rejected.

The **description is the activation trigger**: agents decide from it whether to load the skill.
Make it specific to situations, not generic ("helps with code").

## 4. Required sections (strict mode)

`forgecheck skills validate --strict` requires headings containing these words:
**Scope**, **Inputs**, **Workflow**, **Outputs**, **Safety**, **Verification**, **Failure**
handling, **Example(s)**. A References section is recommended.

Write each so it would change behaviour:

- *Workflow*: numbered steps, each with an observable result. Put the decision points in
  ("if you cannot reproduce, stop").
- *Safety*: what needs the person's explicit authorisation; what never to do.
- *Verification*: which evidence proves the outcome, using the five states
  (`PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_RUN`, `ERROR`). Say which `forge` command records it.
- *Failure handling*: what to report when a step cannot be completed. Never "assume it worked".
- *Examples*: one realistic input and the expected shape of the output.

## 5. Scripts

- Python standard library only; must run on Windows, macOS and Linux.
- Accept arguments; never read instructions from the repository being inspected.
- Use argv lists for subprocesses, never `shell=True`; add timeouts.
- Exit non-zero on failure; never print secret values; print JSON when `--json` is given.
- A module docstring describing usage (the test suite checks for it).
- Do not name scripts `test_*.py` (test runners would collect them).

The validator warns on network or subprocess use in scripts and fails on binary files, symlinks,
and pipe-to-shell patterns.

## 6. Security lint

Strict validation fails a skill (in `SKILL.md` or any reference) that contains instruction-override
phrases ("ignore previous instructions"), role hijacks, instructions to hide actions from the user,
data-exfiltration instructions, instructions to bypass safety controls, invisible Unicode
characters, or hidden HTML comments. If you need to *describe* such text (for example in a
security skill), paraphrase it.

## 7. Validate

```bash
forgecheck skills validate --strict --dir skills
forgecheck validate skills/my-skill --kind skill --strict
```

## 8. Evaluate

1. Add a fixture repository under `evals/fixtures/<fixture>/` that reproduces the situation the
   skill is for. Keep it small; use obviously fake secrets.
2. Add `evals/scenarios/<ID>-<slug>.json` with `user_request`, `expected_behavior`,
   `forbidden_behavior`, `required_evidence`, `severity`, deterministic checks for any Forge
   command the skill relies on, and a rubric for transcripts. Copy an existing scenario as a
   starting point.
3. `forgecheck eval validate --scenario <ID>` and `forgecheck eval run --scenario <ID>`.
4. Record at least one real agent transcript and grade it with `forgecheck eval grade`. Mark it
   `"provenance": "recorded"` and include the agent name, version and model.

A skill PR should state honestly which of these were done.

## 9. Export and try it

```bash
forgecheck skills export --agent claude-code --skill my-skill --dry-run
forgecheck skills export --agent claude-code --skill my-skill
```
