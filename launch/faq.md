# FAQ

**Is this another AI agent?**
No. Forge contains no model and calls no AI API. It gives your existing agent procedures (skills)
and gives you a CLI that checks the result.

**Which agents does it work with?**
The skills use the open Agent Skills format and export to Claude Code, Codex, Gemini CLI, Cursor and
GitHub Copilot directories. The export is tested; real-agent behaviour is not yet evaluated.

**Do I need the skills to use the CLI (or the other way round)?**
No. The CLI is useful on its own in a terminal or in CI. The skills work without the CLI, but then
the agent falls back to the project's own commands and nothing records the evidence.

**Is it safe to run on my repository?**
Without `--execute` Forge only reads. With `--execute` it runs your project's own test/build
commands, which can do anything your tests do. Forge refuses push, publish, deploy and delete
commands, but it is not a sandbox.

**Does it send my code anywhere?**
No. There is no telemetry and no network access except `forge probe` against a host you name.

**How is this different from superpowers / addyosmani/agent-skills / OpenSelfHosting/skills?**
Those are good skill collections and some share the evidence-first idea. Forge's focus is the
executable side: a verification CLI, regression attribution, an execution policy and
evidence-based release verdicts. See docs/COMPETITIVE-ANALYSIS.md.

**Why Python?**
It is installed almost everywhere developers work, and the standard library covers everything
Forge needs, so there are no runtime dependencies.

**Which test runners are understood?**
pytest, unittest, Jest, Go, cargo, plus JUnit XML and TAP files. Others give `INCONCLUSIVE` unless
you provide a JUnit XML report. Parsers for more runners are a good first contribution.

**Why "INCONCLUSIVE" instead of just passing when exit code is 0?**
Because exit 0 with zero tests collected, or with output Forge cannot read, proves nothing.

**The name clashes with Foundry's `forge`.**
Yes. Use `project-forge` or `python -m forge` for now; a rename is under consideration.

**How can I help?**
Record a real agent run on one of the scenarios and share the graded transcript. See
docs/CONTRIBUTOR-ROADMAP.md.
