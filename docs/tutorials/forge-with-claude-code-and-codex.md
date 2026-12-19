# Using Forge with Claude Code and Codex

Forge gives an agent two things: **skills** (procedures it reads) and the **`forge` CLI** (checks
it runs). Neither depends on a particular agent.

## Install the skills where the agent looks for them

```bash
cd /path/to/your/project
forgecheck skills export --agent claude-code     # writes .claude/skills/<skill>/
forgecheck skills export --agent codex           # writes .agents/skills/<skill>/
```

Use `--scope user` to install for every project instead (`~/.claude/skills`, `~/.agents/skills`),
`--dry-run` to preview, and `--skill NAME` to install only some. Forge validates each skill first,
never deletes files, and refuses to overwrite a copy you edited unless you pass `--force` (the old
copy is backed up, not deleted).

Both agents load a skill when its description matches the task, for example asking "this test
fails intermittently, find out why" should activate `systematic-debugging`.

## Make the CLI available to the agent

Install Forge in the environment the agent's shell uses:

```bash
pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
forgecheck doctor
```

The skills tell the agent to run, for example, `forgecheck verify --execute --baseline HEAD` before
claiming a fix works, and `forgecheck report --release` before saying something is ready. If `forge` is
not installed, the skills fall back to the bundled stdlib scripts or plain commands.

If another tool on the machine already provides a `forge` command (Foundry and ForgeCode both
do), use the `forgecheck` command, which is the same program.

## Keep the agent honest

Ask the agent to finish with:

```bash
forgecheck report .forge-evidence --release
```

and paste the verdict. Statements the agent records with `forgecheck note` are shown separately as
"not verified by Forge" and never change the verdict.

## Does it actually help?

That has not been measured yet. You can measure it on your own agent and model with the
benchmark: [Comparing coding agents objectively](compare-agents-objectively.md).
