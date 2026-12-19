# Troubleshooting

Start with `forgecheck doctor`; it reports Python, git, schemas, bundled skills and toolchains.
Add `--json` to any command to see the full structured result.

| Symptom | Likely cause | Fix |
|---|---|---|
| `forge: command not found` / not recognised | Virtual environment not activated, or scripts directory not on `PATH` | Activate the venv, or run `python -m forge ...` |
| A different `forge` runs (e.g. Foundry) | Name collision on `PATH` | Use `forgecheck` or `python -m forge` |
| `forgecheck verify` exits 4 and says *planned only* | Dry run is the default | Add `--execute` after reviewing the plan |
| A check is `NOT_RUN` with "requires --allow-repo-scripts" | The command comes from `package.json` scripts or a Makefile and would run repository code | Read the script; if you trust it, add `--allow-repo-scripts` |
| Exit 5, "blocked by policy" | The command is destructive, publishes, deploys, installs or uses the network | Run it yourself if you intend to. `--allow-install` permits installers in `--cmd` |
| Tests pass but the check is `INCONCLUSIVE` | Zero tests were collected, or Forge could not recognise the test summary | Check the test command; use `forgecheck tests collect report.xml` with a JUnit XML report |
| Python tests run with the wrong interpreter | Forge picked `python`/`py -3` from `PATH` | Set `FORGE_PYTHON` to the interpreter path, or activate the project's venv (`.venv` is detected) |
| On Windows, `python` opens the Microsoft Store | The Store alias is first on `PATH` | Forge prefers `py -3` when it detects the alias; install Python from python.org or set `FORGE_PYTHON` |
| `npm` checks say `node_modules` is missing | Dependencies are not installed | Install them yourself (`npm ci`); Forge never installs automatically |
| `git` section says git is unavailable | git not installed or not on `PATH` | Install git; other commands still work |
| `forgecheck review` says "not a git repository" | `review`/`diff` need git history | Run inside a git work tree, or use `forgecheck scan secrets` |
| `forgecheck report` fails with "not valid JSON" or "schema" | The evidence file is corrupt, hand-edited or from another version | Regenerate it; `forgecheck validate FILE` lists the problems |
| `forgecheck skills export` stops with "differs" | A modified copy already exists | Keep it, or rerun with `--force` (the old copy is moved to `.forge-backups/`) |
| An agent lists a skill twice | Skills exported to two directories the agent reads (e.g. `.claude/skills` and `.agents/skills`) | Keep one; see [COMPATIBILITY.md](COMPATIBILITY.md) |
| `forgecheck probe http` to an internal host times out | Proxy settings; Forge honours `HTTPS_PROXY` except for loopback | Set `NO_PROXY` for the host or test from inside the network |
| Output shows `[REDACTED]` where you expected a value | Redaction matched a secret pattern | Intended. Redaction cannot be disabled in evidence |
| PowerShell refuses `Activate.ps1` | Execution policy | `Set-ExecutionPolicy -Scope Process Bypass`, or call `.venv\Scripts\forge.exe` directly |
| Garbled characters in Windows console | Code page | Forge writes UTF-8 with replacement; use Windows Terminal or `chcp 65001` |

If a problem persists, open an issue with the command, `forgecheck doctor --json` output (it contains
no secrets, but check before posting) and your platform.
