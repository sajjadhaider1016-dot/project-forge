# Agent Compatibility

Forge's skills are written once, in the open Agent Skills format, under `skills/`. Nothing in a
skill directory is specific to one vendor. `forgecheck skills export` copies them into the discovery
directory that each agent's own documentation names. Paths were taken from the vendor pages
linked below on 2026-12-18; vendors change these, so re-check before relying on them.

## Four levels of compatibility

A claim that Forge "works with" an agent can mean four very different things. Forge reports each
one separately and never lets a lower level stand in for a higher one.

| Level | Question | How Forge checks it |
|---|---|---|
| 1. File format | Is every skill valid under the Agent Skills specification? | `forgecheck skills validate --strict`, in CI on every push |
| 2. Export | Do the files land in the directory the agent's documentation names, unchanged? | `tests/test_skills.py::test_export_each_agent` (byte-for-byte) |
| 3. Discovery | Does the running agent list the skills? | Only by starting the real agent; **not done yet for any agent** |
| 4. Behaviour | Does the agent activate the right skill, follow it, run its scripts and finish the task better? | `forgecheck bench` and `forgecheck eval grade` with real agent runs; **not done yet** |

## Compatibility matrix

Last updated 2026-12-19. "PASS" means the check was actually run; "NOT TESTED" means it was not.

| Agent | Version tested | Platform | Integration method | 1. Format | 2. Export | 3. Discovery | 4. Activation / workflow | Limitations |
|---|---|---|---|---|---|---|---|---|
| Claude Code | none | Linux, Windows, macOS (CI) | `.claude/skills/` via `forgecheck skills export` or `npx skills add` | PASS | PASS (both routes) | NOT TESTED | NOT TESTED | The CLI in Forge's build environment is not signed in |
| OpenAI Codex | none | Linux, Windows, macOS (CI) | `.agents/skills/` | PASS | PASS | NOT TESTED | NOT TESTED | No Codex access in the build environment |
| Gemini CLI / Antigravity CLI | none | Linux, Windows, macOS (CI) | `.gemini/skills/` or `.agents/skills/` | PASS | PASS | NOT TESTED | NOT TESTED | Gemini CLI was succeeded by Antigravity CLI; its paths are unchecked |
| Cursor | none | Linux, Windows, macOS (CI) | `.cursor/skills/` or `.agents/skills/` | PASS | PASS | NOT TESTED | NOT TESTED | Cursor's skill docs now redirect to Grok Build docs |
| GitHub Copilot | none | Linux, Windows, macOS (CI) | `.github/skills/` | PASS | PASS | NOT TESTED | NOT TESTED | Reads several directories; avoid exporting twice |
| Windsurf / Devin Desktop | none | Linux, Windows, macOS (CI) | `.windsurf/skills/` | PASS | PASS | NOT TESTED | NOT TESTED | `.devin/skills` is the newer name; both are read |
| Continue | none | n/a | `--agent universal` | PASS | not applicable | NOT TESTED | NOT TESTED | Its skills path is not confirmed in Continue's own docs |
| Any `.agents/skills` client | none | Linux, Windows, macOS (CI) | `.agents/skills/` | PASS | PASS | NOT TESTED | NOT TESTED | |

"Platform" is where the export test runs (GitHub Actions: Ubuntu, Windows, macOS). It says nothing
about where the agent itself was run, because no agent has been run.

### Discovery mechanisms (as documented by each vendor)

| Agent | How it finds skills | Project path | User path |
|---|---|---|---|
| Claude Code | Scans skills directories at start; activates by `description` | `.claude/skills/<name>/SKILL.md` | `~/.claude/skills/` |
| OpenAI Codex | Scans `.agents/skills` from the working directory up to the repository root, then user and system locations | `.agents/skills/` | `~/.agents/skills/` |
| Gemini CLI | Reads `.gemini/skills` and the `.agents/skills` alias; `gemini skills install` also exists | `.gemini/skills/` | `~/.gemini/skills/` |
| Cursor | Reads `.cursor/skills` and `.agents/skills`; also reads `.claude/skills` and `.codex/skills` | `.cursor/skills/` | `~/.cursor/skills/` |
| GitHub Copilot | Project skills in `.github/skills`, `.claude/skills` or `.agents/skills`; personal skills in `~/.copilot/skills` or `~/.agents/skills` | `.github/skills/` | `~/.copilot/skills/` |
| Windsurf / Devin Desktop (Cascade) | Workspace `.windsurf/skills` (legacy name) or `.devin/skills`; also reads `.agents/skills` and, if enabled, `.claude/skills` | `.windsurf/skills/` | `~/.codeium/windsurf/skills/` |
| Continue | A third-party compatibility table lists `.continue/skills`; not confirmed in Continue's own documentation | use `--agent universal` | |

Sources:
[Claude Code](https://code.claude.com/docs/en/skills) ·
[Codex](https://developers.openai.com/codex/skills) ·
[Gemini CLI](https://geminicli.com/docs/cli/skills/) ·
[Cursor](https://cursor.com/docs/context/skills) ·
[GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) ·
[Windsurf / Devin Desktop](https://docs.devin.ai/desktop/cascade/skills) (checked 2026-12-19) ·
[`skills` CLI agent table](https://github.com/vercel-labs/skills/blob/main/docs/agents.md)

## Known differences and limitations

- **Duplicates.** Cursor, Copilot and Gemini CLI read more than one directory. If you export the
  same skills to `.claude/skills` and `.agents/skills`, those agents may list each skill twice.
  The exporter prints a note when this can happen. Pick one directory per project.
- **Frontmatter.** Forge skills use only the spec fields `name`, `description`, `license` and
  `metadata`. Claude's web upload rejects unknown fields; `forgecheck skills validate --strict`
  rejects them too.
- **Scripts.** Skills that ship scripts call them with `python`. An agent without shell access
  (or with shell access disabled by policy) can still follow the written workflow but cannot run
  the scripts or the `forge` CLI.
- **`allowed-tools`.** Not used. It is experimental in the spec and agents interpret it
  differently.
- **Gemini CLI.** Google's documentation says Gemini CLI was succeeded by Antigravity CLI on
  2026-06-18. Forge has not checked Antigravity's skill paths.
- **Cursor.** Cursor's skill documentation now redirects to the Grok Build documentation; the
  paths above come from that page.
- **Windsurf.** Windsurf's skills documentation now lives in the Devin Desktop docs, which call
  `.windsurf/skills` the legacy workspace path and `.devin/skills` the preferred one. Forge writes
  the legacy path because both are read.
- **Verifying behaviour.** Use the benchmark (`forgecheck bench`, see [BENCHMARKS.md](BENCHMARKS.md))
  to measure whether an agent completes tasks better with the skills installed.
- **Native plugins.** Forge ships no Claude Code plugin, Codex plugin or Gemini extension
  manifest. Those are on the [roadmap](../ROADMAP.md).

## Installing with the `skills` CLI instead

The ecosystem installer from vercel-labs works with this repository. Tested on 2026-12-19 on Linux
with `skills` 1.11.0 and Node 22:

```bash
npx skills add sajjadhaider1016-dot/project-forge -a claude-code -y
```

Result: all 15 skills were copied into `./.claude/skills/`, byte-identical to the `main` branch,
plus a `skills-lock.json`. The installed copy passes `forgecheck skills validate --strict --dir
.claude/skills`, and every helper script runs from the installed folder. Use `-a` with another
agent name for other agents; only `claude-code` was tried. Set `DISABLE_TELEMETRY=1` if you do
not want the `skills` CLI to send anonymous telemetry. Forge's own exporter remains useful offline,
for validation-before-copy and for its refuse-to-overwrite behaviour.

## How to add a real integration test

1. Export the skills: `forgecheck skills export --agent <agent>`.
2. Run one of the scenarios in [EVALUATIONS.md](EVALUATIONS.md) with the agent and record the
   transcript in the `forge.transcript` 1.0 format.
3. Grade it: `forgecheck eval grade --transcript run.json`.
4. Record the agent version, model, date and result in this file. Do not mark an agent as
   supported on the basis of a single run.
