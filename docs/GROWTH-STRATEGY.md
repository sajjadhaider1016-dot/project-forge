# Growth Strategy

How Forge should earn users: by being the obvious answer to a specific, painful, widely discussed
problem. Not by volume of skills, star campaigns or hype.

## 1. Positioning

| | |
|---|---|
| **One sentence** | Forge is an open-source toolkit that makes AI coding agents prove their work: engineering skills plus a local CLI that runs the checks and records verifiable evidence. |
| **GitHub description** | Evidence-driven engineering toolkit for AI coding agents: 12 Agent Skills + a local CLI that verifies builds, tests and releases, and never counts "not run" as passed. |
| **Core promise** | Build, debug, test and ship software with evidence, not assumptions. |
| **Is not** | An AI agent, a chatbot, an autonomous developer, a prompt collection, a sandbox, a security audit |

### Extended description

AI coding agents are good at writing code and bad at telling you, accurately, what they verified.
Forge gives them fifteen engineering procedures in the open Agent Skills format (debugging,
testing, review, security, release readiness and more), and a deterministic CLI that does the
verification: it discovers and runs the project's own checks under a strict execution policy,
separates new failures from pre-existing ones, redacts secrets, and writes schema-validated
evidence. Reports keep what Forge verified apart from what the agent claimed, and a release is
`READY` only if the evidence says so. Everything runs locally with Python's standard library.

### Three use cases

1. **"Is it actually done?"** An agent finishes a task; `forgecheck verify --execute --baseline HEAD`
   and `forgecheck report --release` give a factual answer, including what was not verified.
2. **"Did my change break this, or was it already broken?"** Regression attribution against a
   baseline snapshot, without touching the working tree.
3. **Reviewing agent pull requests.** Evidence files and the Markdown report attach to a PR so a
   human reviewer sees commands, exit codes, test counts and findings instead of prose.

### Value propositions

- **Developers:** fewer "it works on my agent" surprises; a 30-second check that tells you what
  really ran; safe defaults that never push, publish or delete.
- **Teams:** a consistent, auditable record of agent work across Claude Code, Codex, Gemini CLI,
  Cursor and Copilot; release gates agents cannot talk their way through; no new SaaS, no data
  leaving the machine.
- **Technical differentiation:** a verification CLI with a five-state model, regression
  attribution, an enforced execution policy and schema-validated, redacted evidence, tested on
  Linux, Windows and macOS. Most skill collections are instructions only; Forge pairs
  instructions with tools that check the result.

## 2. Market observations (2026-12-19)

- The agent-skills space is crowded: aggregated "awesome" lists catalogue thousands of skills
  (for example [heilcheng/awesome-agent-skills](https://github.com/heilcheng/awesome-agent-skills),
  [sickn33/agentic-awesome-skills](https://github.com/sickn33/agentic-awesome-skills)). Competing
  on skill count is pointless.
- "Agents claim done without verifying" is a widely written-about pain:
  [scrum.org](https://www.scrum.org/resources/blog/ai-agents-lie-about-being-done),
  [DEV: "Your AI coding agent is lying when it says done"](https://dev.to/gemyago/your-ai-coding-agent-is-lying-when-it-says-done-2a85),
  [DEV: "Don't ask your coding agent if it worked"](https://dev.to/zlareb1/dont-ask-your-coding-agent-if-it-worked-1fl5),
  and research such as [When Passing Checks Do Not Establish Completion](https://arxiv.org/pdf/2611.22835).
  This is Forge's entry point.
- Skill evaluation tooling exists too (e.g. [agent-skill-eval](https://pypi.org/project/agent-skill-eval/0.5.0/),
  [DEV: "Why AI skills need tests"](https://dev.to/kameshsampath/from-intent-to-evidence-why-ai-skills-need-tests-2j40)).
  Forge should interoperate rather than claim to be first.

## 3. Search intent and keywords

No paid keyword tool was used; intent was judged from what the searches above return. Target
phrases where Forge is a genuinely good answer:

| Intent | Phrases | Page that answers it |
|---|---|---|
| Problem-aware | "AI agent says done but tests not run", "coding agent fake done", "verify AI generated code" | Article 1 (launch/devto-article.md), README first screen |
| Solution-aware | "AI coding agent skills", "agent skills for debugging / code review / release", "cross-agent skills" | README Skills section, docs/COMPATIBILITY.md |
| Task | "is this test failure pre-existing", "regression vs existing failure CI" | Demo 2, CLI reference `--baseline` |
| Tool comparison | "superpowers vs agent-skills", "agent skills evaluation" | docs/COMPETITIVE-ANALYSIS.md |

Applied: repository description and topics, README title and first paragraph, consistent
"evidence-driven engineering toolkit for AI coding agents" phrasing, descriptive doc titles, demo
pages named after the problem they solve. Not done: keyword stuffing, doorway pages, generated
articles.

## 4. Documentation website: decision

**Not now.** GitHub renders the Markdown docs well, they are already searchable on GitHub, and a
second copy would drift. A site becomes worth it when there are tutorials and external users
asking for search and navigation. When that happens, use MkDocs Material built directly from
`docs/` in a GitHub Pages workflow, so there is exactly one source.

## 5. Launch sequence (maintainer-approved steps only)

1. Fix blockers in [LAUNCH-READINESS-REPORT.md](LAUNCH-READINESS-REPORT.md) (notably: decide the name).
2. Record at least one real agent transcript per headline scenario; publish raw results.
3. Upload the social preview (`assets/social-preview.png`) in repository settings; enable
   Discussions; create labels.
4. Post the launch package in `launch/`, one community at a time, after reading each community's
   self-promotion rules. Answer every comment. Never use alternate accounts, vote rings or paid
   promotion.
5. Turn the most common questions into FAQ entries and issues.

## 6. Retention over attention

Measure what people *keep doing* ([GROWTH-METRICS.md](GROWTH-METRICS.md)): repeat use in CI,
evidence files committed to repositories, returning contributors, recorded transcripts. Fix
onboarding failures first: each one costs more users than any launch post wins.
