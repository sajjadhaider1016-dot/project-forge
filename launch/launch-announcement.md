# Project Forge 0.1: make coding agents prove their work

Coding agents are fast. They are much less reliable at telling you what they actually verified.
"All tests pass" can mean the tests passed, nothing ran, zero tests were collected, or the
failures were "unrelated".

**Project Forge** is an open-source, local-first toolkit for that gap:

- **15 engineering skills** in the open Agent Skills format: debugging, testing, code review,
  security, dependency review, incident investigation, CI/CD, deployment and release readiness,
  among others. They install into Claude Code, Codex, Gemini CLI, Cursor, Copilot and Windsurf.
- **CI output** as JUnit, SARIF or GitHub annotations, and a GitHub Action (experimental).
- **`forgecheck bench`**, a benchmark harness for measuring an agent with and without the skills.
  No real-agent results yet.
- **`forge`, a small CLI** (Python standard library only) that runs the project's own checks under
  a strict execution policy and records the results as structured, redacted evidence.

What Forge focuses on (other skill collections, such as OpenSelfHosting/skills, share parts of this):

- Five states (`PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_RUN`, `ERROR`); "not run" is never success.
- `forgecheck verify --baseline HEAD` tells you which failures are **new** and which were already there.
- A release verdict (`READY` / `NOT_READY` / `INCONCLUSIVE`) computed only from checks Forge ran.
  Agent claims are shown separately and never count.
- Refuses `git push`, publishing, deploys and deletes. Plans before it runs anything.

Try it:

```bash
pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
forgecheck demo create B && cd api-regression
forgecheck verify . --check test --execute
```

**Limitations, honestly:** the CLI is tested on Linux, Windows and macOS, but the skills have not
yet been evaluated inside real agents. That is the most useful thing you could help with. Forge is
not a sandbox and its scanners are heuristics.

Repository: https://github.com/sajjadhaider1016-dot/project-forge (Apache-2.0)
