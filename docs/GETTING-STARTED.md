# Getting Started

This walk-through takes about ten minutes. It assumes Forge is installed
([INSTALLATION.md](INSTALLATION.md)) and uses a copy of a bundled fixture so you can follow
along without touching your own code.

## 1. Check the environment

```bash
forgecheck doctor
```

## 2. Get a practice repository

```bash
forgecheck demo create B          # B-api-regression: a small JSON API with a regression
cd api-regression
```

`forgecheck demo create` copies a bundled scenario into a new directory, initialises git and
commits the starting state. It never overwrites an existing directory. `forgecheck demo list` shows
all seventeen scenarios.

## 3. Discover the project

```bash
forgecheck inspect .
```

Forge lists the discovered test command as *not run*. Nothing has been executed yet.

## 4. Plan, then run the tests

```bash
forgecheck verify . --check test                 # plan only: NOT_RUN, exit 4
forgecheck verify . --check test --execute --evidence-out .forge-evidence/verify.json
```

The second command fails: one of three tests fails (`test_missing_user_returns_404`).
That is the fixture's deliberate regression.

## 5. Fix it the systematic way

Open `src/userapi/app.py`. `get_user` returns 500 for unknown users. Replace the function body so
that a missing user returns `404, {"error": "not found"}`, then re-run:

```bash
forgecheck verify . --check test --check build --execute --evidence-out .forge-evidence/verify.json
forgecheck scan secrets . --evidence-out .forge-evidence/secrets.json
forgecheck review . --evidence-out .forge-evidence/review.json
```

## 6. Record what you believe but did not verify

```bash
forgecheck note .forge-evidence/review.json --source agent --basis hypothesis \
  --text "No caller relies on the old 500 response."
```

## 7. Report

```bash
forgecheck report .forge-evidence --release --format md --out forge-report.md
```

Open `forge-report.md`. Checks Forge ran are under *Verified by Forge*; your note is under
*Agent- and user-reported statements (not verified by Forge)*.

## 8. Use the skills with your agent

```bash
cd /path/to/your/real/project
forgecheck skills export --agent codex          # or claude-code, gemini-cli, cursor, github-copilot
```

Then ask your agent, for example: *"Use the systematic-debugging skill: the `/users/<id>`
endpoint returns 500 for unknown users."* The skill tells the agent to reproduce first, record
evidence with `forge`, and report anything it could not verify.

Real recorded runs of these steps are in the demos: [../examples/demos/](../examples/demos/README.md).
