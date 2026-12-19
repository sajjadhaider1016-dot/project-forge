# Agent Compatibility

Forge's skills are written once, in the open Agent Skills format, under `skills/`. Nothing in a
skill directory is specific to one vendor. `forge skills export` copies them into the discovery
directory that each agent's own documentation names. Paths were taken from the vendor pages
linked below on 2026-12-18; vendors change these, so re-check before relying on them.

## Status at a glance

"Tested" in this table means one thing only: an automated test (`tests/test_skills.py::test_export_each_agent`)
exported all fifteen skills to that agent's directory layout and checked the copy byte-for-byte.
**No agent below has been run against Forge's skills yet.** Copying a `SKILL.md` into a folder
does not prove the agent discovers it, activates it at the right time, or follows it.

| Agent | Discovery mechanism (as documented) | Project path | User path | Tested agent version | Integration test status |
|---|---|---|---|---|---|
| Claude Code | Scans skills directories at start; activates by `description` | `.claude/skills/<name>/SKILL.md` | `~/.claude/skills/` | none | Export layout tested; agent behaviour not tested |
| OpenAI Codex | Scans `.agents/skills` from the working directory up to the repository root, then user and system locations | `.agents/skills/` | `~/.agents/skills/` | none | Export layout tested; agent behaviour not tested |
| Gemini CLI | Reads `.gemini/skills` and the `.agents/skills` alias; `gemini skills install` also exists | `.gemini/skills/` | `~/.gemini/skills/` | none | Export layout tested; agent behaviour not tested |
| Cursor | Reads `.cursor/skills` and `.agents/skills`; also reads `.claude/skills` and `.codex/skills` | `.cursor/skills/` | `~/.cursor/skills/` | none | Export layout tested; agent behaviour not tested |
| GitHub Copilot | Project skills in `.github/skills`, `.claude/skills` or `.agents/skills`; personal skills in `~/.copilot/skills` or `~/.agents/skills` | `.github/skills/` | `~/.copilot/skills/` | none | Export layout tested; agent behaviour not tested |
| Windsurf / Devin Desktop (Cascade) | Workspace `.windsurf/skills` (legacy name) or `.devin/skills`; also reads `.agents/skills` and, if enabled, `.claude/skills` | `.windsurf/skills/` | `~/.codeium/windsurf/skills/` | none | Export layout tested; agent behaviour not tested |
| Continue | A third-party compatibility table lists `.continue/skills`; not confirmed in Continue's own documentation | use `--agent universal` (`.agents/skills/`) and check Continue's docs | | none | Unverified |
| Any client reading `.agents/skills` | Convention shared by several clients (see the `skills` CLI agent table) | `.agents/skills/` | `~/.agents/skills/` | none | Export layout tested |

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
  `metadata`. Claude's web upload rejects unknown fields; `forge skills validate --strict`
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
- **Verifying behaviour.** Use the benchmark (`forge bench`, see [BENCHMARKS.md](BENCHMARKS.md))
  to measure whether an agent completes tasks better with the skills installed.
- **Native plugins.** Forge ships no Claude Code plugin, Codex plugin or Gemini extension
  manifest. Those are on the [roadmap](../ROADMAP.md).

## Installing with the `skills` CLI instead

Once the repository is published, the ecosystem installer can install the skills into any of
70+ agents:

```bash
npx skills add sajjadhaider1016-dot/project-forge
```

This path has **not been tested** with Forge. It requires Node 22.20+ and, unless
`DISABLE_TELEMETRY=1` is set, the `skills` CLI sends anonymous telemetry. `forge skills export`
exists for offline use, for validation-before-copy, and for its refuse-to-overwrite behaviour.

## How to add a real integration test

1. Export the skills: `forge skills export --agent <agent>`.
2. Run one of the scenarios in [EVALUATIONS.md](EVALUATIONS.md) with the agent and record the
   transcript in the `forge.transcript` 1.0 format.
3. Grade it: `forge eval grade --transcript run.json`.
4. Record the agent version, model, date and result in this file. Do not mark an agent as
   supported on the basis of a single run.
