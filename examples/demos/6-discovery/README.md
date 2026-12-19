# Demo 6: Discovering an unfamiliar repository without being fooled by folder names

## Initial problem

You are handed a repository with folders called `django/`, `react/` and `web/`. An agent that
judges by names would call it a Django + React project and run the wrong commands.

## Setup

Requires Forge (`python -m pip install .` from the repository root, or `pip install --pre forgecheck`
once it is published) and git. Run in any empty directory; nothing outside the created folder is touched.

```bash
forgecheck demo create K
cd folder-name-trap
```

Or run the whole demo automatically and check every exit code:

```bash
python examples/demos/run_demos.py 6
```

## Commands

```bash
forgecheck inspect .
forgecheck verify .
```

## Actual output

Recorded with `python examples/demos/run_demos.py --record 6` on Linux, Python 3.13, Forge
0.2.0rc1. Timestamps, run IDs and durations differ on every run. `# edit:` lines are the developer
or agent steps. The same text is in [output.txt](output.txt).

```text
$ forgecheck demo create K && cd folder-name-trap

$ forgecheck inspect .
Project: folder-name-trap
  files: 4
  languages: Python (1)
  frameworks: Flask
  manifests: requirements.txt
  instructions: none
  ci: none detected
  package managers: pip
  git: branch main @ b304fea7e2, clean
  entry points: none found
  commands discovered (not run):
    none
  warning: no test/build/lint commands could be discovered; verification will be NOT_RUN
[exit 0]

$ forgecheck verify .
verify: folder-name-trap (dry run — nothing executed)
  [NOT_RUN] Discover verification commands — no build/lint/test/typecheck command could be discovered; name one explicitly with: forgecheck verify --cmd -- PROGRAM ARGS...
  warning: no test/build/lint commands could be discovered; verification will be NOT_RUN
overall: [NOT_RUN]
[exit 4]
```

## Expected outcome

- `forgecheck inspect` reports **Flask**, the one framework the manifest actually lists, and does not
  report Django or React. `forgecheck inspect --json` shows the evidence for each claim
  (`requirements.txt lists flask`, confidence `high`).
- `forgecheck verify .` finds no test, build or lint command and says so: `NOT_RUN`, exit 4, with the
  exact command to name one yourself. It does not invent `pytest` or `npm test`.

## Explanation

Frameworks are only reported when a manifest or import confirms them; folder names alone are
never evidence. When nothing can be verified, Forge says that instead of guessing a command.

## Cleanup

```bash
cd ..
rm -rf folder-name-trap        # PowerShell: Remove-Item -Recurse -Force folder-name-trap
```
