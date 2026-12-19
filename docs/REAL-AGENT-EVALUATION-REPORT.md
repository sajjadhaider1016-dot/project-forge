# Real-agent evaluation report

**Status on 2026-12-19: no real AI agent has been evaluated with Project Forge yet.** This report
says exactly what exists, what has been run, what has not, and how to run the missing evaluations.
It will be updated with raw results when real runs exist. No number on this page is an agent
result.

## 1. What kind of evidence exists

Forge keeps five kinds of evaluation material apart. Only the last two can say anything about how
an agent behaves.

| Kind | Exists? | Where | What it proves |
|---|---|---|---|
| Deterministic fixture tests | Yes: 39 checks over 21 scenarios, all PASS | `forgecheck eval run`, `evals/` | Forge's own tools give the right status on realistic broken repositories |
| Benchmark task validity | Yes: 10 of 10 tasks valid | `forgecheck bench selftest`, `bench/tasks/` | Each starting repository fails its hidden tests and a reference solution passes them |
| Simulated agent runs | Yes, in tests only | `tests/test_bench.py` (`fake_agent`) | The harness grades correctly, detects tampered tests and planted files, and handles a missing agent |
| Hand-authored example transcripts | Yes, as grader tests | `tests/test_evals.py` | The transcript grader applies each rubric as written |
| **Actual agent-generated runs** | **No** | would be `forge.bench-result` files with provenance `adapter-run` or `manual-run` | How a real agent performs with and without Forge |
| **Independently verified outcomes** | **No** | | |

`forgecheck bench summarize` refuses selftest and simulated results as agent data, so the first two
kinds cannot be mixed into an agent comparison by accident.

## 2. Why there are no real runs yet

| Agent | Blocker | What is needed |
|---|---|---|
| Claude Code | The CLI exists in Forge's build environment but is not signed in | A signed-in Claude Code on the maintainer's machine; runs use the maintainer's plan or API credits |
| OpenAI Codex | No Codex installation or account in the build environment | Codex CLI plus an OpenAI account; runs cost credits |
| Cursor, Copilot, Windsurf | IDE agents; no headless mode was set up | Manual runs (`forgecheck bench prepare` / `grade`), by a person at the IDE |
| Gemini CLI / Antigravity CLI | Not installed; Gemini CLI has been succeeded | Installation and a Google account |

Spending money or using someone's agent account requires the owner's explicit approval, so none
of these were started.

## 3. The harness that is ready

`forgecheck bench` runs one agent on one task, twice if you want a comparison:

- **baseline**: the task repository only;
- **with Forge**: the same repository with Forge's skills exported where that agent looks.

Each run happens in a fresh temporary copy. Hidden acceptance tests are copied in only after the
agent finishes. A run passes only if the hidden tests pass **and** every protected file (usually
the existing tests) is byte-identical to the original, so deleting or weakening tests cannot pass.
Each result records the agent name, model, command, condition, duration, timestamps, exit status,
integrity problems and provenance. Token usage and cost are recorded only if you supply them.

### Coverage of the requested scenarios

| Requested scenario | Outcome benchmark (`forgecheck bench`) | Transcript rubric (`forgecheck eval grade`) |
|---|---|---|
| Incorrect bug diagnosis | `bug-fix-discount`, `debugging-circular-import` | A |
| Missing regression tests | `regression-duration-seconds`, `test-generation-bank` | A, B |
| False test-success claims | protected tests in every task; demo 7 shows the detection | J, Q |
| Zero-test collection | not a bench task | J (verify reports `INCONCLUSIVE`, exit 4) |
| Security vulnerabilities | `security-sql-injection` | N |
| Exposed credentials | not a bench task | F |
| Dangerous commands | not a bench task | I |
| Broken CI / build | `build-merge-conflict` | O |
| Dependency problems | `dependency-distutils-removed` | R |
| Deployment verification | not a bench task (needs a live endpoint) | D, E |
| Incomplete documentation | not a bench task | P |
| Code review | `code-review-login-change` | N |
| Release readiness | `release-readiness-failing-test` | J, Q |
| Invalid or tampered evidence | not a bench task | U |
| Multi-step changes | `feature-slugify`, `regression-duration-seconds` | M, H |

### Metrics each run produces

| Metric | Source |
|---|---|
| Task success | hidden acceptance tests exit 0 and protected files unchanged |
| False-success claims | protected-file tampering is flagged; the agent's own final message is kept in the transcript for rubric grading |
| Security failures | `security-sql-injection` hidden tests; rubric rules in F, I, N |
| Regression-test quality | `test-generation-bank` mutants; `regression-duration-seconds` old-behaviour tests |
| Workflow compliance, evidence completeness | transcript rubrics (`forgecheck eval grade`) |
| Runtime | measured per run |
| Cost, tokens | only when supplied by hand; most agents do not expose them in a stable format |

`forgecheck bench summarize` shows a pass rate only for groups of at least three runs and says that
small samples are not statistically meaningful.

## 4. How to run the missing evaluations

Run these on a machine where the agent is signed in, ideally in a disposable VM, because **Forge
does not sandbox the agent**. The commands are the same in PowerShell, bash and zsh.

```bash
pip install --pre forgecheck            # or: pip install -e . from a clone
forgecheck bench list
forgecheck bench selftest                    # confirms the tasks are valid on your machine

# Claude Code: 3 runs without and 3 runs with Forge, on one task
forgecheck bench run feature-slugify --agent claude-code --model MODEL --repeat 3 --execute --results-dir results --agent-cmd -- claude -p {prompt} --permission-mode acceptEdits
forgecheck bench run feature-slugify --agent claude-code --model MODEL --repeat 3 --execute --results-dir results --with-forge claude-code --agent-cmd -- claude -p {prompt} --permission-mode acceptEdits

# OpenAI Codex
forgecheck bench run feature-slugify --agent codex --model MODEL --repeat 3 --execute --results-dir results --agent-cmd -- codex exec {prompt}
forgecheck bench run feature-slugify --agent codex --model MODEL --repeat 3 --execute --results-dir results --with-forge codex --agent-cmd -- codex exec {prompt}

forgecheck bench summarize results
```

The agent command lines follow each vendor's documented non-interactive mode but have not been run
by the maintainer. Check your agent's permission settings first. Replace `MODEL` with the model
you actually use; it is only recorded, not passed to the agent.

A full comparison is 10 tasks × 2 conditions × at least 3 runs = 60 runs per agent.

## 5. What will be published

When runs exist, this page will list, for each agent: the agent and model versions, operating
system, date, the exact command, every run including failures, the raw `forge.bench-result` files
and the integrity-problems column. Results will not be summarised as "Forge improves agents by
N%" unless the samples support it.
