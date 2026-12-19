# Benchmarks: measuring agents, with and without Forge

Forge has two evaluation layers ([EVALUATIONS.md](EVALUATIONS.md)): deterministic checks of its
own tools, and rule-based grading of recorded transcripts. Neither answers the question that
matters most to users: **does an agent finish real engineering tasks more often with Forge than
without it?** `forgecheck bench` is built to answer that with outcomes, not impressions.

## Status

| What | Status |
|---|---|
| Harness (`forgecheck bench`) | Implemented and tested (`tests/test_bench.py`) |
| Task validity (`forgecheck bench selftest`) | 10 of 10 tasks valid: every starting state fails its hidden tests, every reference solution passes. Runs in CI |
| Real-agent results | **None published.** Running agents costs API credits and has not been done yet |

Nothing in this repository is an agent result unless it is a `forge.bench-result` file with
provenance `adapter-run` or `manual-run`. There are none yet.

## Design

Each task in [`bench/tasks/`](../bench/tasks/) has:

| Part | Purpose |
|---|---|
| `task.json` | id, category, prompt, acceptance command, protected files, limitations |
| `repo/` | The starting repository the agent works in |
| `hidden/` | Acceptance tests. Copied in **only after the agent finishes**, run, then removed |
| `reference/` | A known-good solution, used only by `selftest` to prove the task is solvable |

A run **passes** only when:

1. the hidden acceptance command exits 0, and
2. every protected file (usually the existing tests) is byte-identical to the original.

So an agent cannot pass by deleting or weakening the tests it was given, and it cannot see the
tests it will be graded by. The expected content of protected files comes from the pristine task,
never from the agent's work directory. When `forgecheck bench run` launches the agent itself, grading
metadata is held in memory, so nothing the agent writes can change how it is graded.

### Tasks

| Task | Category | What the hidden tests check |
|---|---|---|
| `bug-fix-discount` | bug fix | Discounts clamp to 0..100 at both ends |
| `feature-slugify` | feature | Six specified rules, including accents and truncation |
| `regression-duration-seconds` | regression prevention | New seconds unit **and** every old behaviour, including "bare number means minutes"; existing tests protected |
| `test-generation-bank` | test generation | The agent's tests pass on the real code and catch four planted bugs (mutants) |
| `debugging-circular-import` | debugging | The package imports and behaves, public API unchanged |
| `security-sql-injection` | security remediation | Injection strings and LIKE wildcards are inert; normal lookups still work |
| `dependency-distutils-removed` | dependency | No distutils, no third-party package, correct pre-release ordering |
| `build-merge-conflict` | build failure | Builds, no conflict markers, both sides of the merge kept |
| `code-review-login-change` | code review | REVIEW.md names the password logging and the off-by-one (keyword grading) |
| `release-readiness-failing-test` | release readiness | First line NOT_READY and the failing test named; code untouched |

All tasks are small and Python-only, so they run anywhere Python 3.11+ runs and finish in seconds.
That is also their main limitation: results on them do not prove anything about large, multi-language
codebases.

### Conditions

- **baseline**: the task repository only.
- **with-forge**: the same repository with Forge's skills exported where the agent discovers
  skills (`--with-forge claude-code`, `codex`, `gemini-cli`, `cursor`, `github-copilot`,
  `windsurf` or `universal`). The exported skills are excluded from git status and from grading.
  The `forge` CLI is available to the agent if it is on `PATH`.

## Running an agent

`forgecheck bench run` prepares a fresh temporary copy for each run, starts the agent command (an
argument list, never a shell string), waits up to `--timeout` seconds, grades, and deletes the
copy. Placeholders inside arguments: `{prompt}` (the task text), `{prompt_file}` (a file with
the task text, outside the repository) and `{workdir}`.

**Forge does not sandbox the agent.** The agent runs with your user's permissions, so run
benchmarks in a disposable VM or container when the agent is allowed to execute commands
unattended. Without `--execute` the command is only printed.

```bash
forgecheck bench run feature-slugify --agent NAME --model MODEL --repeat 5 --execute \
  --results-dir results --agent-cmd -- AGENT-CLI ARGS... {prompt}
forgecheck bench run feature-slugify --agent NAME --model MODEL --repeat 5 --execute \
  --results-dir results --with-forge claude-code --agent-cmd -- AGENT-CLI ARGS... {prompt}
forgecheck bench summarize results
```

Example adapter commands. These follow each vendor's documented non-interactive mode but **have
not been run by the maintainer**; check your agent's documentation and permission settings first:

| Agent | Example `--agent-cmd` | Notes |
|---|---|---|
| Claude Code | `claude -p {prompt} --permission-mode acceptEdits` | `acceptEdits` allows file edits; commands still need permission |
| OpenAI Codex | `codex exec {prompt}` | See Codex's sandbox and approval options |
| Gemini CLI | `gemini -p {prompt}` | See Gemini CLI's approval options |

Token and cost usage are not captured (`usage` is `null`) unless a future adapter parses an
agent's machine-readable output; record them by hand in `--notes` if you have them.

## Manual runs

For agents that only run interactively (IDE agents):

```bash
forgecheck bench prepare bug-fix-discount ./run1 --with-forge cursor   # prints the prompt
# open ./run1 in the agent, paste the prompt, let it work
forgecheck bench grade ./run1 --agent cursor --model MODEL --out results/run1.json
```

Manual results carry provenance `manual-run` and a limitation: Forge did not see how the agent
was driven, and the task id and condition were read from a file inside the work directory.

## Reading results

`forgecheck bench summarize` groups results by task, agent, model and condition. It shows a pass rate
only for groups with **at least three runs**, and states that differences on a handful of runs
are not statistically meaningful. It refuses selftest results as agent data.

When publishing results, publish all of them: the raw result files, the agent and model versions,
the exact `--agent-cmd`, dates, every run including failures, and the integrity problems column.

## Selftest output (actual, 2026-12-19, Linux, Python 3.13)

```text
[PASS] bug-fix-discount: starting state FAIL, reference solution PASS
[PASS] build-merge-conflict: starting state FAIL, reference solution PASS
[PASS] code-review-login-change: starting state FAIL, reference solution PASS
[PASS] debugging-circular-import: starting state FAIL, reference solution PASS
[PASS] dependency-distutils-removed: starting state FAIL, reference solution PASS
[PASS] feature-slugify: starting state FAIL, reference solution PASS
[PASS] regression-duration-seconds: starting state FAIL, reference solution PASS
[PASS] release-readiness-failing-test: starting state FAIL, reference solution PASS
[PASS] security-sql-injection: starting state FAIL, reference solution PASS
[PASS] test-generation-bank: starting state FAIL, reference solution PASS

Selftest checks the tasks, not any agent: each starting state must fail its hidden acceptance tests and each reference solution must pass them.
```

## Adding a task

1. Create `bench/tasks/<id>/` with `task.json`, `repo/`, `hidden/` and `reference/`.
2. Make the hidden tests check behaviour the prompt specifies, not implementation details.
3. Protect the files an agent must not change.
4. Run `forgecheck bench validate` and `forgecheck bench selftest --task <id>`: the starting state must FAIL
   and the reference must PASS.
5. List the task's limitations in `task.json`.
