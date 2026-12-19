# Skills guide

Project Forge ships fifteen skills in the open [Agent Skills](https://github.com/agentskills/agentskills)
format, under [`skills/`](../skills/). Each one is a folder with a `SKILL.md` (metadata plus a short
workflow) and, where it helps, `references/` for detail, `scripts/` for executable helpers and
`assets/` for templates. Agents load the metadata first and read the rest only when the skill is
activated (progressive disclosure).

Every skill has the same sections: **Scope**, **Inputs**, **Workflow**, **Outputs**, **Safety**,
**Verification**, **Failure handling**, **Examples** and **References**. When to activate a skill
is stated in its `description`, which is what agents read to decide.

## The twelve core engineering skills

| # | Engineering area | Skill(s) | Executable helper | Evaluation scenario(s) |
|---|---|---|---|---|
| 1 | Project discovery | [`project-discovery`](../skills/project-discovery/SKILL.md) | `repo_snapshot.py` | K |
| 2 | Requirements engineering | [`requirements-engineering`](../skills/requirements-engineering/SKILL.md) | none (a writing task) | L |
| 3 | Architecture and planning | [`implementation-planning`](../skills/implementation-planning/SKILL.md), [`architecture-decisions`](../skills/architecture-decisions/SKILL.md) | ADR template in `assets/` | M, T |
| 4 | Software development | [`software-development`](../skills/software-development/SKILL.md) | uses `forgecheck verify --baseline` | C, H |
| 5 | Systematic debugging | [`systematic-debugging`](../skills/systematic-debugging/SKILL.md) | `repro.py` | A |
| 6 | Test engineering | [`test-engineering`](../skills/test-engineering/SKILL.md) | `inventory_tests.py` | B |
| 7 | Code review | [`code-review`](../skills/code-review/SKILL.md) | uses `forgecheck review` | N |
| 8 | Security engineering | [`security-engineering`](../skills/security-engineering/SKILL.md) | `secret_scan.py` | F, G |
| 9 | CI/CD engineering | [`ci-cd-engineering`](../skills/ci-cd-engineering/SKILL.md) | `ci_inventory.py` | O |
| 10 | Deployment engineering | [`deployment-engineering`](../skills/deployment-engineering/SKILL.md) | `healthcheck.py` | D, E, I |
| 11 | Documentation engineering | [`documentation-engineering`](../skills/documentation-engineering/SKILL.md) | `check_docs.py` | P |
| 12 | Release engineering | [`release-readiness`](../skills/release-readiness/SKILL.md) | uses `forgecheck report --release` | J, Q |

Two further skills cover situations the core twelve do not:

| Skill | Use it for | Helper | Scenario |
|---|---|---|---|
| [`dependency-review`](../skills/dependency-review/SKILL.md) | Supply-chain and reproducibility risk in manifests and lockfiles | `dep_inventory.py` | R |
| [`incident-investigation`](../skills/incident-investigation/SKILL.md) | Impact, timeline and root cause of a production incident | `log_timeline.py` | S |

"Architecture and planning" is two skills on purpose: a plan for a change and a recorded decision
between technologies are different jobs with different outputs.

## Working without the Forge CLI

Skills do not require `forge` to be installed. Every helper script is a single file that uses only
the Python standard library, so an agent can run it straight from the installed skill folder:

```bash
python .claude/skills/project-discovery/scripts/repo_snapshot.py .
python .claude/skills/security-engineering/scripts/secret_scan.py .
python .claude/skills/test-engineering/scripts/inventory_tests.py .
```

Every script answers `--help`, prints JSON, never prints secret values, and uses exit codes `0`
(nothing found), `1` (findings) and `2` (bad input). Where a skill step names a `forge` command,
the skill also describes what to do without it. What you lose without the CLI: the five-state
evidence files, baseline comparison, the release verdict and redaction of command output.

## Installing the skills

| Route | Command | Tested |
|---|---|---|
| Forge exporter | `forgecheck skills export --agent claude-code` (or `codex`, `gemini-cli`, `cursor`, `github-copilot`, `windsurf`, `universal`, `all`) | Yes, byte-for-byte, every agent layout (`tests/test_skills.py`) |
| `skills` CLI (vercel-labs) | `npx skills add sajjadhaider1016-dot/project-forge -a claude-code` | Yes, once, on 2026-12-19 with `skills` 1.11.0: all 15 installed into `.claude/skills/`, byte-identical to `main` |
| Manual copy | copy `skills/<name>/` into your agent's skills folder | n/a |

Installing a skill only puts files where the agent looks. Whether the agent then discovers,
activates and follows it is a separate question; see [COMPATIBILITY.md](COMPATIBILITY.md).

## Checking a skill

```bash
forgecheck skills validate --strict              # bundled skills
forgecheck skills validate --strict --dir .claude/skills   # an installed copy
```

`--strict` rejects frontmatter fields outside the specification, names that do not match the
folder, oversized files, invisible Unicode and instruction-injection phrases. CI runs it on every
push.

## Writing a new skill

See [SKILL-AUTHORING.md](SKILL-AUTHORING.md) for the format and
[SKILL-CONTRIBUTION-GUIDE.md](SKILL-CONTRIBUTION-GUIDE.md) for how proposals are accepted. A new
skill needs a real problem, an evaluation scenario and tests for any script it ships.
