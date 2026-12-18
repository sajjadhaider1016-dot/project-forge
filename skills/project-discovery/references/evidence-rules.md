# Evidence rules for discovery claims

| Claim | Sufficient evidence | Not sufficient |
|---|---|---|
| Language X is used | Source files with X's extension outside vendored/build dirs | A single generated file; files only in `node_modules/`, `vendor/`, `dist/` |
| Framework F is used | Dependency in a manifest (`package.json` dependencies, `pyproject.toml` project.dependencies, `requirements*.txt`, `go.mod` require, `Cargo.toml` dependencies, `pom.xml`/`build.gradle`), or F's config file (`next.config.*`, `angular.json`, `manage.py` importing django) | Folder names, README mentions, a single import in an unused file |
| Command C runs the tests | C appears in a manifest script, Makefile target, CI workflow, or follows the tool's convention for a detected config (e.g. `[tool.pytest]` → `python -m pytest`) | "Most projects use npm test" |
| The tests pass | A test run you executed in this session, with exit code and summary | CI badge, README claim, a previous session |
| Component A calls component B | Code citation `path:line` showing the call | Directory naming |
| Environment variable V is required | V read in code (`os.environ`, `process.env`, config loader) or listed in an env template | Guessing from the service name |

Tag each statement in your summary:

- **observed** — you saw it in a file or command output this session (cite it).
- **inferred** — a reasonable conclusion from observed facts (say from what).
- **unknown** — could not be determined; say what would resolve it.

Monorepos: run discovery per package root (each directory with its own
manifest) and summarise how packages depend on each other (workspace config,
path dependencies).
