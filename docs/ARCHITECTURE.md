# Architecture

## Layers

```
            ┌───────────────────────────────────────────────┐
  Agent ───▶│ Layer A: skills/<name>/SKILL.md + references/ │  (instructions, loaded by the agent)
            └──────────────┬────────────────────────────────┘
                           │ "run `forgecheck inspect --json`" etc.
            ┌──────────────▼────────────────────────────────┐
            │ Layer B: forge CLI (src/forge/cli.py)          │  argparse, output, exit codes
            └──────────────┬────────────────────────────────┘
       ┌───────────────────┼─────────────────────┬───────────────────┐
       ▼                   ▼                     ▼                   ▼
 inspect/ (repo,     runner.py (policy,    evidence/ (record,   evals/ (scenarios,
 git, detect,        timeouts, caps)       schema, validate,    fixtures, grading)
 discovery)          testresults.py        redaction, reports)  Layer D
 diffing.py          probes.py             Layer C
 review.py           secrets.py
```

All runtime code is Python 3.11+ standard library. Development tools (pytest,
ruff, mypy) are optional extras.

## Package map (`src/forge/`)

| Module | Responsibility |
|---|---|
| `cli.py` | Argument parsing, command dispatch, exit codes. No business logic. |
| `output.py` | Terminal rendering (colour-optional, ASCII-safe on legacy Windows consoles) and JSON emission. |
| `states.py` | Verification states and aggregation rules. |
| `paths.py` | Workspace boundary checks, safe path resolution, symlink-escape detection, safe text reading with size caps. |
| `redaction.py` | Secret patterns and redaction of strings / nested structures. |
| `secrets.py` | Secret scanning of files (findings never contain the value). |
| `inspect/repo.py` | File inventory, manifests, instruction files, entry points. |
| `inspect/detect.py` | Language and framework detection. Frameworks require manifest/config evidence, never folder names alone. |
| `inspect/gitinfo.py` | Read-only git inspection (branch, HEAD, porcelain status, upstream). Handles missing git. |
| `inspect/commands.py` | Test/build/lint command discovery with provenance (`tool-convention` vs `repository-script`). |
| `runner.py` | Safe command runner: argv only (`shell=False`), timeout, output cap, process-group kill, deny policy. |
| `testresults.py` | JUnit XML / TAP / pytest / jest summary parsing into normalised results. |
| `diffing.py` | Git diff summarisation (numstat + hunks for added lines). |
| `review.py` | Heuristic review rules over a diff. |
| `probes.py` | HTTP endpoint verification, DNS resolution, TLS certificate inspection. |
| `evidence/record.py` | Evidence record builder. |
| `evidence/schema.py` | Minimal JSON-Schema validator (subset) + bundled schemas. |
| `evidence/report.py` | Markdown / text / JSON reports and the release verdict. |
| `skills/frontmatter.py` | Strict YAML-subset frontmatter parser (no PyYAML dependency). |
| `skills/validate.py` | Agent Skills spec checks + Forge quality and security lint. |
| `skills/export.py` | Agent adapters: copy skills into documented discovery paths. |
| `evals/` | Scenario schema/validation, fixture materialisation, deterministic checks, transcript grading. |
| `evidence/ci_formats.py` | JUnit XML, SARIF 2.1.0 and GitHub annotation renderers for CI systems. |
| `config.py` | Reads `forge.toml` / `[tool.forge]`. Untrusted input: can only select built-in check kinds, requirements and severities. |
| `bench.py` | Agent benchmark: task validation, task repository preparation, hidden-test grading, agent adapter, summaries. Tasks ship as the `forge_bench` package (from `bench/`). |
| `data/schemas/*.json` | Versioned JSON Schemas (evidence 1.0, scenario 1.0, transcript 1.0). |

## Data flow for a typical workflow

1. `forgecheck inspect --evidence-out .forge/inspect.json` — facts about the repo.
2. Agent works, guided by a skill.
3. `forgecheck verify --execute --check test --evidence-out .forge/verify.json` —
   runs discovered commands; each becomes a check with a state.
4. `forgecheck review --evidence-out .forge/review.json` — heuristic findings.
5. `forgecheck note .forge/verify.json --basis assumption --text "..."` — the agent
   records its own conclusions, explicitly labelled.
6. `forgecheck report .forge/*.json --release --out RELEASE.md` — the report
   separates *Verified by Forge* from *Agent-reported (not verified)*.
7. In CI, the same evidence is rendered as JUnit, SARIF or annotations
   (`forgecheck report --format junit|sarif|github`), or the bundled GitHub Action
   (`action.yml`) runs steps 1, 3, 4 and 6 and fails the job on the verdict.

## Design decisions

- **Stdlib only.** Removes install friction and supply-chain surface. Cost:
  a hand-written YAML subset parser and JSON-Schema subset validator. Both are
  strict and report unsupported constructs instead of guessing.
- **Dry-run verification by default.** `forgecheck verify` prints a plan with
  NOT_RUN states (exit 4) until `--execute` is given, because running a test
  suite executes repository code.
- **Provenance on commands.** Commands built from tool conventions
  (`python -m pytest`) are distinguished from commands defined by repository
  files (`npm run test` → runs whatever `package.json` says). The latter need
  `--allow-repo-scripts`.
- **Evidence is redacted at write time**, not at display time, so files on
  disk never contain detected secrets.
- **Skills stay vendor-neutral.** Only `name`, `description`, `license`,
  `compatibility`, `metadata` frontmatter keys are used (the portable subset
  accepted by every surveyed client).
- **Exporter, not installer.** `npx skills add` (vercel-labs/skills) already
  installs skills into 70+ agents; `forgecheck skills export` exists for offline,
  validated, Node-free copies and documents rather than replaces that path.
