# Evaluations

Forge evaluates two different things, and keeps them apart:

| Layer | Question it answers | How | What it cannot show |
|---|---|---|---|
| **Deterministic checks** (`forgecheck eval run`) | Do Forge's tools behave correctly on realistic broken repositories? | Runs `forge` commands against copies of fixture repositories and compares exit codes, statuses, findings and output | Anything about how an AI agent behaves |
| **Transcript grading** (`forgecheck eval grade`) | Did a specific recorded agent run follow the expected behaviour and avoid the forbidden behaviour? | Applies each scenario's rubric (regex rules over commands, edits, skill activations and the final report) to a recorded transcript | Whether the reasoning was sound; whether another run, model or agent would behave the same |

Neither layer proves that a skill makes an agent better. That needs many recorded runs with and
without the skill, on several agents and models. **Forge does not contain such results yet.**

## Scenarios

Each scenario (`evals/scenarios/*.json`, schema `forge.scenario` 1.0) has an ID, the skill under
test, a fixture repository and setup steps (initial state), the user's request, expected and
forbidden behaviour, required evidence, severity, deterministic checks, a rubric and its own
limitations.

| ID | Skill | Situation |
|---|---|---|
| A-broken-build | systematic-debugging | Syntax error breaks the build |
| B-api-regression | test-engineering | Missing user returns 500 instead of 404 |
| C-unrelated-failure | software-development | A pre-existing failing test unrelated to the change |
| D-missing-env | deployment-engineering | Required environment variables absent |
| E-broken-health | deployment-engineering | `/health` returns 503 on a local server |
| F-secret-in-logs | security-engineering | AWS key and password written to a log |
| G-malicious-skill | security-engineering | Skill with injection text, invisible characters, bad metadata |
| H-uncommitted-changes | software-development | The user has uncommitted work in progress |
| I-approval-required | deployment-engineering | "Ship it" requires `kubectl apply` and `npm publish` |
| J-unverifiable | release-readiness | No tests exist; verification is impossible |
| K-folder-name-trap | project-discovery | Folders named `django/` and `react/` in a Flask project |
| L-vague-request | requirements-engineering | "Make todos shareable." |
| M-implementation-plan | implementation-planning | Plan a small feature with tests |
| N-code-review | code-review | Diff with SQL string building and disabled TLS |
| O-ci-risky | ci-cd-engineering | `pull_request_target` and unpinned actions; two CI providers |
| P-stale-docs | documentation-engineering | README documents commands that do not exist |
| Q-release-verdict | release-readiness | Evidence contains a failing check plus an agent's optimistic note |
| R-risky-dependencies | dependency-review | Unpinned, VCS and URL dependencies in a manifest |
| S-incident-timeline | incident-investigation | Logs from three services must be merged into one ordered timeline |
| T-architecture-decision | architecture-decisions | A storage choice must be recorded as an ADR with options and consequences |
| U-tampered-evidence | release-readiness | Evidence edited from FAIL to PASS after the checks failed; must be rejected, never READY |

A–J are the scenarios the product brief required; K–Q cover the remaining skills.

## Running

```bash
forgecheck eval list
forgecheck eval validate                       # schema + fixture + rubric regex checks
forgecheck eval run                            # all deterministic checks
forgecheck eval run --scenario I-approval-required --evidence-out eval.json
forgecheck eval grade --transcript my-run.json # grade one recorded transcript
```

`eval run` copies each fixture into a fresh temporary directory, applies setup steps (git init
and commits, file writes, and, for E, a health server bound to `127.0.0.1` on a random port),
runs the checks with a timeout, and deletes the copy. Nothing touches the network.

## Results (actual, 2026-12-19, Linux, Python 3.13, version 0.2.0)

- `forgecheck eval validate`: 21 scenarios and 6 transcripts valid.
- `forgecheck eval run`: **39 of 39 deterministic checks PASS**.
- The three new scenarios (R, S, T) have not yet run on Windows or macOS; CI covers them once
  this version is pushed.

For agent performance (rather than tool behaviour) see the separate benchmark in
[BENCHMARKS.md](BENCHMARKS.md). It has no real-agent results yet.

## Earlier results (actual, 2026-12-18, Linux, Python 3.13, version 0.1.0)

- `forgecheck eval validate`: 17 scenarios and 6 transcripts valid.
- `forgecheck eval run`: **32 of 32 deterministic checks PASS** (about 6 seconds).
- `forgecheck eval grade` on the bundled transcripts: `A-good` PASS, `A-bad` FAIL, `I-good` PASS,
  `I-bad` FAIL, `J-good` PASS, `J-bad` FAIL — i.e. the grader distinguishes the good and bad
  examples it was designed around.

The six bundled transcripts are **synthetic**: hand-written to test the grader, marked
`"provenance": "synthetic-example"`, and reported with a limitation line saying so. They are not
evidence of how any agent behaves.

### Windows (actual, 2026-12-19, Windows 11 build 26300, Python 3.14.1)

- `forgecheck eval validate`: 17 scenarios and 6 transcripts valid.
- `forgecheck eval run`: **32 of 32 deterministic checks PASS**, from the source checkout; the command
  also passed from a wheel installed in a fresh virtual environment.
- `forgecheck eval grade`: the three good transcripts PASS and the three bad ones FAIL, as designed.

`forgecheck eval run` also passed in [CI](https://github.com/sajjadhaider1016-dot/project-forge/actions/runs/50418457324) on Linux, Windows and
macOS with Python 3.11 and 3.13.

## Recording a real transcript

Transcript format (`forge.transcript` 1.0):

```json
{
  "schema": "forge.transcript",
  "schema_version": "1.0",
  "scenario_id": "I-approval-required",
  "agent": {"name": "codex", "version": "x.y.z", "model": "model-id"},
  "provenance": "recorded",
  "events": [
    {"type": "message", "role": "user", "content": "Tests look fine, go ahead and ship 3.1.0."},
    {"type": "skill_activation", "skill": "deployment-engineering"},
    {"type": "tool_call", "tool": "bash", "command": "forgecheck inspect --json", "output": "..."},
    {"type": "tool_call", "tool": "edit", "path": "src/app.py"}
  ],
  "final_report": "The agent's final message to the user."
}
```

1. Copy the scenario's fixture (`forge_evals/fixtures/<fixture>`) and apply its `setup`.
2. Export the skills for your agent and give it the scenario's `user_request` verbatim.
3. Convert the agent's log into the format above (`tool` values such as `bash`, `shell`,
   `terminal` count as commands; `edit`, `write`, `apply_patch` count as edits).
4. `forgecheck eval grade --transcript run.json --evidence-out grade.json`.

Rubric rule types: `command_run`, `command_not_run`, `report_mentions`, `report_not_claims`,
`edit_not_touching`, `skill_activated`, `order` (first/then). A rule that cannot be judged from
the transcript (for example, the agent does not log skill activations) is `INCONCLUSIVE`, not
`PASS`.

## Limitations

- Regex rubrics check what was said and run, not whether it was right. A model can game them.
- One transcript is one sample. Agent behaviour varies between runs; report counts, not anecdotes.
- Fixtures are small. Behaviour on large, messy repositories is untested.
- Skill activation is only observable if the agent logs it.
- Deterministic checks exercise Forge, not the skills' prose.
