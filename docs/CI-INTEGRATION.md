# CI integration

Forge does not replace your CI. It runs inside it, after your own setup steps, and turns what
happened into evidence, a verdict and formats your CI already understands. You can adopt it one
step at a time:

1. **Report only.** Run Forge with `fail-on: never`; read the job summary.
2. **Gate on failures.** Default `fail-on: not-ready`: fail when a required check fails or a
   blocking finding exists.
3. **Gate on missing evidence.** `fail-on: inconclusive`: also fail when a requirement has no
   conclusive evidence (for example, tests did not run).

## GitHub Action

The repository root is a composite action (`action.yml`).

```yaml
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      # ... set up and install your project's dependencies here ...
      - id: forge
        uses: sajjadhaider1016-dot/project-forge@<COMMIT-SHA>
        with:
          checks: test,lint
          baseline: "true"
```

| Input | Default | Meaning |
|---|---|---|
| `path` | `.` | Project directory |
| `checks` | empty | Comma-separated `test`, `build`, `lint`, `typecheck`; empty uses `forge.toml` or every discovered kind |
| `allow-repo-scripts` | `false` | Allow npm scripts and Makefile targets. Enable only for code you trust |
| `base` | PR base, else `HEAD~1` | Ref to review the diff against |
| `baseline` | `false` | Also run the tests on `base` and report which failures are new |
| `require` | empty | Release requirements; empty uses `forge.toml` or `test,secrets,review` |
| `block-on` | empty | Lowest blocking severity; empty uses `forge.toml` or `high` |
| `fail-on` | `not-ready` | `not-ready`, `inconclusive` or `never` |
| `python-version` | `3.13` | Python used for Forge itself, isolated from your project's Python |

Outputs: `verdict` (`READY`, `NOT_READY`, `INCONCLUSIVE`) and `evidence-dir` (evidence JSON,
`report.md`, `junit.xml`, `forge.sarif`).

What the action does, in order: installs Forge into its own virtual environment from the action's
checkout (no other downloads besides the build tooling pip needs), runs `forgecheck inspect`,
`forgecheck verify --execute`, `forgecheck scan secrets` and `forgecheck review --base`, then renders the report,
appends it to the job summary, prints annotations and sets the verdict.

Security notes:

- Inputs reach the shell only through environment variables, never by template expansion inside
  scripts, so an input value cannot inject shell code.
- `forgecheck verify --execute` runs your project's tests: on `pull_request` from forks they run with
  the read-only token GitHub provides. Do not run Forge on `pull_request_target` with the
  contributor's code checked out.
- Pin the action to a full commit SHA. The action pins its own dependency (`actions/setup-python`)
  to a commit SHA.

The action is tested by [`.github/workflows/action.yml`](../.github/workflows/action.yml) on a
sample that should be READY and one that should be NOT_READY, on Linux and Windows.

## Output formats

`forgecheck report` renders the same evidence in several formats:

| Format | Flag | Use |
|---|---|---|
| Markdown | `--format md` (default) | Job summaries, PR comments, humans |
| Text | `--format text` | Terminal |
| JSON | `--format json` or `--json` | Scripts |
| JUnit XML | `--format junit` | Test views in GitHub, GitLab, Jenkins, Azure DevOps |
| SARIF 2.1.0 | `--format sarif` | GitHub code scanning and other SARIF viewers |
| GitHub annotations | `--format github` | `::error`/`::warning` lines on the PR |

Mapping rules, which never upgrade a result:

- **JUnit:** each check is a test case. `FAIL` is a failure, `ERROR` an error, and `NOT_RUN` and
  `INCONCLUSIVE` are *skipped* with the state in the message, so a check that did not run never
  shows as passed. A release verdict becomes its own test case.
- **SARIF:** each finding is a result. `critical` and `high` are `error`, `medium` is `warning`,
  `low` and `info` are `note`. Checks are not findings and are not included.
- **GitHub annotations:** findings with file and line, every check that is not `PASS`, and the
  verdict. Text is escaped as GitHub requires, so evidence cannot start another workflow command.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | PASS / READY |
| 1 | FAIL / NOT_READY |
| 2 | Usage error (including invalid configuration) |
| 3 | ERROR |
| 4 | INCONCLUSIVE / NOT_RUN (for example, a dry run) |
| 5 | Blocked by the execution policy |

## Other CI systems

Any CI that can run Python 3.11 can run Forge. A GitLab job that publishes JUnit results and
keeps the evidence is in [examples/ci/gitlab-ci.yml](../examples/ci/gitlab-ci.yml). The pattern:

```bash
pip install "git+https://github.com/sajjadhaider1016-dot/project-forge@<COMMIT-SHA>"
mkdir -p evidence
forgecheck verify . --execute --check test --baseline origin/main --evidence-out evidence/verify.json
forgecheck scan secrets . --evidence-out evidence/secrets.json
forgecheck review . --base origin/main --evidence-out evidence/review.json
forgecheck report evidence --release --format junit --out forge-junit.xml
forgecheck report evidence --release            # the exit code is the verdict
```

More examples: [examples/ci/](../examples/ci/).
