# Comparing coding agents objectively

Demos and anecdotes are not evidence that an agent, a model or a skill set is better. Outcomes on
fixed tasks with hidden tests, repeated, are. `forgecheck bench` provides that harness.

## 1. Check the tasks are fair

```bash
forgecheck bench list
forgecheck bench selftest
```

`selftest` proves each task's starting state fails its hidden acceptance tests and a reference
solution passes them. It says nothing about any agent.

## 2. Decide the comparison

Change one thing at a time: the same agent and model **with** and **without** Forge's skills; or
two models with the same agent; or two agents on the same tasks.

## 3. Run several times

Agents are non-deterministic. Run each condition at least three times per task, more for
decisions that matter:

```bash
forgecheck bench run feature-slugify --agent NAME --model MODEL --repeat 5 --execute \
  --results-dir results --agent-cmd -- AGENT-CLI ARGS... {prompt}
forgecheck bench run feature-slugify --agent NAME --model MODEL --repeat 5 --execute \
  --results-dir results --with-forge claude-code --agent-cmd -- AGENT-CLI ARGS... {prompt}
```

Forge does not sandbox the agent: run benchmarks in a disposable VM or container.

## 4. Summarise without overclaiming

```bash
forgecheck bench summarize results
```

Pass rates appear only for groups with at least three runs. With five runs per condition, a
difference of one run is noise. Report every run, the agent and model versions, the exact command,
the date, and the integrity column (runs that modified protected files).

## 5. Publish what you measured, and only that

Raw result files are JSON (`forge.bench-result` 1.0). Share them with the summary. Say which tasks
you ran; results on ten small Python tasks do not generalise to every codebase.

Methodology: [BENCHMARKS.md](../BENCHMARKS.md).
