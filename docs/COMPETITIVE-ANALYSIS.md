# Competitive Analysis

Research date: 2026-12-18. Sources were read directly (README, LICENSE and
spec files fetched from `raw.githubusercontent.com`, vendor documentation
pages). Star counts and adoption figures are deliberately omitted: they change
daily and were not needed for any decision. Where a project could not be
located, that is stated.

## 1. Projects examined

| Project | What it is | License | Install / integration | Source |
|---|---|---|---|---|
| **obra/superpowers** | A "complete software development methodology" built from composable skills plus a bootstrap skill (`using-superpowers`) that makes agents use them. Workflow: brainstorm → spec → plan → worktree → subagent-driven development with TDD → review → finish branch. | MIT | Native plugin/extension per harness: Claude Code plugin marketplace, Codex plugin marketplace, Cursor `/add-plugin`, Gemini CLI `gemini extensions install`, Copilot CLI plugin, OpenCode, Pi and others. | [README](https://github.com/obra/superpowers/blob/main/README.md), [LICENSE](https://github.com/obra/superpowers/blob/main/LICENSE) |
| **addyosmani/agent-skills** | 26 skills (25 lifecycle + meta skill) with 10 slash commands (`/spec`, `/plan`, `/build`, `/test`, `/review`, `/ship`…). Skills contain verification gates and "anti-rationalization tables". | MIT | `npx skills add addyosmani/agent-skills`; Claude Code marketplace; Codex plugin; `gemini skills install`; Antigravity; Cursor via `.cursor/skills`; Copilot via instructions/personas. | [README](https://github.com/addyosmani/agent-skills/blob/main/README.md), [LICENSE](https://github.com/addyosmani/agent-skills/blob/main/LICENSE) |
| **OpenSelfHosting/skills** | 14 portable skills (onboarding, debugging, review, TDD changes, CI triage, security review, dependency health, migration review, API contracts, docs, PR prep, release readiness, skill authoring, research). Explicit principle "Evidence over confidence theater". Includes a dependency-free structural validator, tests and evaluation cases, and states that these "do not prove that every language-model output will follow a skill". | MIT | `npx skills add OpenSelfHosting/skills` | [README](https://github.com/OpenSelfHosting/skills/blob/main/README.md) |
| **OpenHands** (+ `OpenHands/extensions`, formerly `skills`) | A full agent platform (local GUI/CLI, Docker/VM backends, cloud). Its extensions registry holds skills (`skills/<name>/SKILL.md`, AgentSkills-style) and plugins with hooks/scripts. | MIT (core repo LICENSE) | Skills loaded by the OpenHands agent; registry repo | [OpenHands README](https://github.com/OpenHands/OpenHands/blob/main/README.md), [extensions README](https://github.com/OpenHands/skills/blob/main/README.md) |
| **"Software Tester Skills"** | No repository by this exact name was found. The closest match is **petrkindlmann/qa-skills**: 50 QA skills plus a local Node QA runner that discovers the test command, "runs bounded checks, and produces `report.html`, JSON evidence" and keeps "missing tools, no observed tests, skipped work" visible. | MIT | `npx skills add petrkindlmann/qa-skills`; runner via `npm run qa` | [README](https://github.com/petrkindlmann/qa-skills/blob/main/README.md) |
| **Agent Skills specification** (`agentskills/agentskills`) | The open format: `SKILL.md` with YAML frontmatter (`name`, `description` required; `license`, `compatibility`, `metadata`, experimental `allowed-tools`), optional `scripts/`, `references/`, `assets/`, progressive disclosure (<500 lines recommended). Ships `skills-ref`, a Python reference validator marked "for demonstration purposes only". | Apache-2.0 (code), CC-BY-4.0 (docs) | n/a | [spec source](https://github.com/agentskills/agentskills/blob/main/docs/specification.mdx), [skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref) |
| **vercel-labs/skills** (`npx skills`) | The de-facto installer: add/find/install/sync/list/use/check/update/remove/init; lock file with content hash; supports 70+ agents with a documented path table. Sends anonymous telemetry unless `DISABLE_TELEMETRY=1`. Requires Node ≥ 22.20. | MIT | npm | [README](https://github.com/vercel-labs/skills/blob/main/README.md), [agents table](https://github.com/vercel-labs/skills/blob/main/docs/agents.md) |

## 2. Feature comparison

Legend: ✔ present, ◐ partial, – absent/not found. Based only on the documents
cited above; features not described there are marked "–" and may exist.

| Feature | superpowers | addy agent-skills | OpenSelfHosting | qa-skills | Forge 0.1 |
|---|---|---|---|---|---|
| Lifecycle workflow skills | ✔ | ✔ | ✔ | ◐ (QA focus) | ✔ (12) |
| Executable CLI producing structured evidence | – | – | ◐ (repo validator only) | ✔ (QA runner, Node) | ✔ (Python, stdlib) |
| Explicit multi-state verification (PASS/FAIL/INCONCLUSIVE/NOT_RUN/ERROR) | – | – | ◐ (principle) | ◐ ("remain visible") | ✔ |
| Secret redaction in recorded output | – | – | – | – | ✔ |
| Execution policy (dry-run default, deny list, timeouts) | – | – | – | ◐ ("bounded checks") | ✔ |
| Skill behaviour evaluations | ✔ (Quorum harness, separate repo) | – | ✔ (eval cases) | ✔ (fault-injection lab) | ✔ (scenarios + transcript grader) |
| Cross-agent distribution | ✔ (native plugins, many hosts) | ✔ | ✔ (via `npx skills`) | ✔ | ◐ (`npx skills` + offline exporter for 5 agents) |
| Release go/no-go skill | ◐ (finishing branch) | ✔ (`/ship`) | ✔ | ✔ | ✔ + `forgecheck report --release` |

## 3. Integration approaches observed

1. **Native plugin per harness** (superpowers, addy): best UX, but one
   packaging format per vendor to maintain.
2. **`npx skills add`** (addy, OpenSelfHosting, qa-skills): one command,
   70+ agents, but requires Node and copies files only.
3. **Shared `.agents/skills/` directory**: now read by Codex, Gemini CLI,
   Cursor/Grok Build and GitHub Copilot (see `docs/COMPATIBILITY.md`).

## 4. Strengths and weaknesses

- superpowers — strength: opinionated end-to-end methodology, broad native
  integration, a real eval harness. Weakness for our goals: verification is
  performed and reported by the agent itself; no structured evidence output.
- addy agent-skills — strength: breadth (26 skills), slash commands, adoption
  docs. Weakness: Markdown only; no tooling to check claims.
- OpenSelfHosting — strength: nearly identical philosophy (evidence, safety,
  portability, evals, honest limits). Weakness: no runtime tool; evidence stays
  narrative.
- qa-skills — strength: a real runner with JSON evidence and honest gaps.
  Weakness for our goals: QA-scoped, Node toolchain, not a general workflow.
- `npx skills` — strength: the installer the ecosystem uses. Weakness: needs
  Node, has telemetry by default; does not validate quality or safety.

## 5. Where Forge can differ (and where it cannot)

Forge does **not** claim to be first or only. In particular:
- "Evidence over confidence" is already the stated principle of
  OpenSelfHosting/skills and visible in qa-skills.
- Lifecycle skill packs already exist in at least three mature forms.
- Evaluation of skill behaviour already exists (superpowers-evals, qa-skills lab).

Forge's specific contribution is the **combination**: general lifecycle skills
whose verification steps call a **stdlib-only, cross-platform CLI** that emits
**schema-validated, redacted evidence with five explicit states**, a
**release verdict computed from evidence rather than agent opinion**, and a
**transcript grader** that checks recorded agent behaviour against
forbidden/required actions.

## 6. Deliberately not duplicated

- An installer/marketplace (use `npx skills add`; Forge's exporter is offline
  fallback only).
- Native plugin manifests per vendor (left as future work; see ROADMAP).
- Framework-specific QA depth (Playwright/Cypress recipes) — qa-skills covers
  this well.
- Subagent orchestration methodology — superpowers covers this.

## 7. Naming collision (risk)

- **ForgeCode** is listed in the `skills` CLI agent table with a `.forge/skills/`
  project directory. Forge therefore stores evidence in `.forge-evidence/` by
  convention, never `.forge/`.
- **Foundry** (Ethereum toolkit) installs a binary named `forge`. Forge also
  installs `project-forge` as an alias entry point; `python -m forge` always
  works. A rename before public release should be considered (ROADMAP).
