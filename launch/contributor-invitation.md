# Contributor invitation (draft)

For a pinned GitHub Discussion or issue. Not posted.

---

**Help measure whether skills actually make coding agents better**

Most agent-skill projects say their skills help. Forge is trying to find out. `forgecheck bench` has
ten small tasks (a bug fix, a regression, a SQL injection, a broken dependency and so on), each
graded by hidden tests the agent never sees. Each task runs with and without the skills.

What would help most:

1. **Run the benchmark with an agent you already use.** Three or more runs per task and condition.
   Share the raw JSON files from `--results-dir`, including the bad runs.
   Instructions: [docs/BENCHMARKS.md](../docs/BENCHMARKS.md).
2. **Add a task in another language** (JavaScript/TypeScript, Go, Rust). `forgecheck bench selftest`
   tells you when it is valid.
3. **Teach Forge to parse another test runner** (.NET, Maven/Gradle, PHPUnit, RSpec).

Smaller starting points are labelled `good first issue`. The
[contributor roadmap](../docs/CONTRIBUTOR-ROADMAP.md) says where each piece of code lives and how to
know you are done. Questions are welcome in Discussions.

— Sajjad Haider, maintainer
