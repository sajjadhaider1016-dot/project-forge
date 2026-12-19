# Quickstart

Six steps, about five minutes. You need Python 3.11+ and git. Nothing here needs an account, an
API key, Docker or network access after installation. The commands are identical in PowerShell,
bash and zsh unless a line says otherwise.

## 1. Install

```bash
python -m pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
forgecheck doctor
```

On Windows, use `py -m pip` if `python` is not on `PATH`. When the release candidate is on PyPI,
`python -m pip install --pre forgecheck` will work too. The command is `forgecheck`; `forge` and
`project-forge` are aliases kept for compatibility (`forge` clashes with Foundry's tool).

`forgecheck doctor` checks Python, git and the bundled skills and schemas. It ends with `overall: [PASS]`.

## 2. Inspect a project

```bash
cd path/to/your/project
forgecheck inspect .
```

Read-only. Shows languages, frameworks (only with evidence from a manifest or import), package
managers, CI, containers and infrastructure, security-sensitive paths, git state and the test,
build and lint commands Forge discovered. Nothing is executed.

## 3. Give the skills to your agent

```bash
forgecheck skills export --agent claude-code
```

Other targets: `codex`, `gemini-cli`, `cursor`, `github-copilot`, `windsurf`, `universal`
(`.agents/skills/`) or `all`. Add `--dry-run` to see what would be written. Existing files are
never overwritten without `--force`. Alternative: `npx skills add sajjadhaider1016-dot/project-forge`.

## 4. Run verification

```bash
forgecheck verify .
forgecheck verify . --execute --evidence-out .forge-evidence/verify.json
```

The first command only shows the plan: each check is `NOT_RUN`. The second runs the discovered
commands (they are your repository's own scripts, so only do this in a repository you trust) and
writes evidence. Add `--baseline HEAD` to separate failures your change introduced from failures
that were already there.

## 5. Collect the rest of the evidence

```bash
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck review . --evidence-out .forge-evidence/review.json
```

The secret scan never prints secret values. The review looks at uncommitted changes (or
`--base REF`) and reports findings with severity, `file:line`, evidence, impact and a fix.

## 6. Get a release verdict

```bash
forgecheck report .forge-evidence --release --format text
```

The verdict is `READY`, `NOT_READY` or `INCONCLUSIVE`, with the reason for each gap. A check that
never ran is never counted as passed. Use `--require test,build,secrets,review` to say what a
release needs, or put it in `forge.toml` ([CONFIGURATION.md](CONFIGURATION.md)).

## Exit codes

| Code | Meaning |
|---|---|
| 0 | OK / PASS / READY |
| 1 | FAIL / NOT_READY |
| 2 | Usage error |
| 3 | ERROR (Forge could not do the check) |
| 4 | INCONCLUSIVE or NOT_RUN |
| 5 | Blocked by the command policy |

## Next

- Practice repositories: `forgecheck demo list`, then `forgecheck demo create B`.
- Seven recorded walk-throughs: [examples/demos](../examples/demos/README.md).
- In CI: [CI-INTEGRATION.md](CI-INTEGRATION.md).
- Something went wrong: [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
