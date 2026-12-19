# FAQ

**What is Project Forge in one sentence?**
A local CLI and a set of agent skills that check, with evidence, whether software an AI agent
worked on really builds, passes its tests, introduces no new failures, leaks no secrets and is
ready to release.

**Is it an AI agent?**
No. Forge contains no model and makes no network calls (except `forge probe` against hosts you
name). It is the verification layer next to whichever agent you use.

**Which agents does it work with?**
Any agent that can run a command can use the CLI. The skills follow the open Agent Skills format
and export to Claude Code, OpenAI Codex, Gemini CLI, Cursor, GitHub Copilot and Windsurf. The
export layout is tested; whether a given agent follows the skills well has not been measured yet
([BENCHMARKS.md](BENCHMARKS.md)).

**Does it need an API key, an account or a server?**
No. Python 3.11+ and, for diff-based features, git.

**Will it run my tests without asking?**
No. `forge verify` only plans until you pass `--execute`. Commands defined by the repository
(npm scripts, Makefile targets) also need `--allow-repo-scripts`. Destructive, publishing and
deployment commands are refused.

**Is it a sandbox?**
No. With `--execute`, your project's tests run with your permissions. Use a container or VM for
untrusted code.

**My agent said "all tests pass". Why does Forge say INCONCLUSIVE?**
Because Forge counts only what it ran and could read. A run whose output has no recognisable test
summary, a skipped check, or a check that never ran is not proof of success. See
[VERIFICATION-METHODOLOGY.md](VERIFICATION-METHODOLOGY.md).

**How does it know a failure is new?**
`forge verify --execute --baseline main` runs the same test command on a snapshot of `main`
(via `git archive`, without touching your working tree) and compares the failing test names.

**Can a pull request weaken the release gate through `forge.toml`?**
It can choose a weaker built-in policy, but it can never add commands, and every verdict prints
the effective policy and its source. Pass `--require`/`--block-on` in CI if the gate must be
fixed. See [CONFIGURATION.md](CONFIGURATION.md).

**Does a clean secret scan mean my code is secure?**
No. The scanner finds common secret patterns. Forge's review is heuristic. Neither is a security
audit. See [SECURITY-GUARANTEES.md](SECURITY-GUARANTEES.md).

**Is it on PyPI?**
Not yet. The name `project-forge` is taken on PyPI by another project, so a package name has to
be chosen first ([NAME-EVALUATION.md](NAME-EVALUATION.md)). Install from GitHub meanwhile.

**Why does `forge` conflict with another tool on my machine?**
Foundry and ForgeCode also install a `forge` command. Use the `project-forge` command, which is
installed alongside and behaves the same.

**Does it collect telemetry?**
No.

**Who maintains it?**
Sajjad Haider, the project's founder. Contributions are welcome: [CONTRIBUTING.md](../CONTRIBUTING.md).
