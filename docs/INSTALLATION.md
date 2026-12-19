# Installation

Forge needs **Python 3.11 or newer**. Git is optional but needed for `diff`, `review` and the git
section of `inspect`. No other runtime dependency, no network access, no API key and no Docker
is required.

Forge is **not published to PyPI yet**. The quickest install is straight from GitHub:

```bash
python -m pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
```

Or install from a clone or from a wheel you build, as below.

## 1. From a clone (all platforms)

Linux / macOS:

```bash
git clone https://github.com/sajjadhaider1016-dot/project-forge.git
cd project-forge
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
forgecheck doctor
```

Windows PowerShell:

```powershell
git clone https://github.com/sajjadhaider1016-dot/project-forge.git
cd project-forge
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install .
forgecheck doctor
```

If PowerShell refuses to run `Activate.ps1`, either run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that window, or skip activation
and call `.venv\Scripts\forge.exe` directly.

For development use `python -m pip install -e ".[dev]"` (adds pytest, ruff, mypy, build).

## 2. As a Python package (wheel)

```bash
python -m pip install build
python -m build --wheel
python -m pip install dist/forgecheck-0.2.0-py3-none-any.whl
```

The wheel contains the CLI, the schemas, the fifteen skills (`forge_skills`), the evaluation
scenarios and fixtures (`forge_evals`) and the benchmark tasks (`forge_bench`). `pipx install .` also works if you prefer an isolated
tool install.

The distribution is named `forgecheck` (the brand stays Project Forge; `project-forge` on PyPI is an
unrelated project). It installs the command `forgecheck` plus two aliases, `forge` and
`project-forge`. The docs use `forgecheck`; use it too if another `forge` (for example Foundry's or ForgeCode's) is
earlier on your `PATH`, or run `python -m forge`.

## 3. Skills only, through ecosystem tooling

If you only want the skills, not the CLI:

```bash
npx skills add sajjadhaider1016-dot/project-forge   # untested
```

Or copy a skill directory from `skills/` into your agent's skills directory by hand. The skills
work without the CLI, but steps that say "run `forge ...`" will tell the agent to fall back to
the project's own commands.

## 4. Agent-specific installation

From the root of the project you want the agent to work on:

```bash
forgecheck skills export --agent claude-code      # -> .claude/skills/
forgecheck skills export --agent codex            # -> .agents/skills/
forgecheck skills export --agent gemini-cli       # -> .gemini/skills/
forgecheck skills export --agent cursor           # -> .cursor/skills/
forgecheck skills export --agent github-copilot   # -> .github/skills/
```

Add `--scope user` to install into your home directory instead, `--dry-run` to preview, and
`--skill NAME` (repeatable) to export a subset. If a skill already exists with different content
the export stops; `--force` replaces it after moving the old copy to `.forge-backups/` next to
the skills directory. Nothing is deleted.

## 5. Validate the installation

```bash
forgecheck version
forgecheck doctor                     # Python, git, schemas and bundled skills
forgecheck skills validate --strict   # all 15 should be PASS
forgecheck eval run                   # 37 deterministic checks against the bundled fixtures
forgecheck bench selftest             # 10 benchmark tasks: reference solutions pass, starting states fail
```

`forgecheck eval run` copies fixtures into a temporary directory and runs `forge` against them. It
takes around 10–20 seconds and needs no network.

## Uninstall

`python -m pip uninstall forgecheck`. Exported skills are plain directories; remove them from
the agent's skills directory yourself.
