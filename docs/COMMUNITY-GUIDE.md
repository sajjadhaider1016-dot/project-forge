# Community Guide

How the Forge community works: where to talk, how issues are triaged, and what maintainers commit
to. Everything here is public so that contributors never need private instructions.

## Where things happen

| Place | Use it for |
|---|---|
| Issues | Bugs, feature requests, skill proposals (templates provided) |
| Pull requests | Changes; every PR runs tests, lint, security, skill and documentation checks |
| Discussions (if enabled) | Questions, show-and-tell, recorded agent runs, ideas not yet ready for an issue |
| Security advisories | Vulnerabilities, privately ([SECURITY.md](../SECURITY.md)) |

## Labels

| Label | Meaning |
|---|---|
| `good first issue` | Small, well-described, no deep context needed; a maintainer will help |
| `help wanted` | Maintainers would welcome a contribution |
| `bug` | Forge behaves differently from its documentation |
| `enhancement` | New capability or improvement |
| `security` | Hardening or a security-relevant change (vulnerabilities go to advisories, not issues) |
| `documentation` | Docs only |
| `skills` | Skill content or skill tooling |
| `cli` | The `forge` command-line tool |
| `agent-integration` | Claude Code, Codex, Gemini CLI, Cursor, Copilot or other agents |
| `evaluation` | Scenarios, fixtures, transcripts, grading |

## Triage

1. New issues are labelled within about a week (best effort; volunteers).
2. Bugs need a reproduction: command, output, `forgecheck doctor --json`, platform.
3. A good first issue states the files involved, the expected change and how to test it.
4. Skill proposals follow [SKILL-CONTRIBUTION-GUIDE.md](SKILL-CONTRIBUTION-GUIDE.md).

## Maintainer commitments

- Review pull requests against written criteria (CONTRIBUTING, this guide), not taste.
- Never merge a change that weakens a security guarantee without documenting why.
- Never publish results, adoption numbers or benchmarks that cannot be reproduced.
- Credit contributors in the changelog.

## Behaviour

The [Code of Conduct](../CODE_OF_CONDUCT.md) applies everywhere. Honest disagreement about
engineering is welcome; personal attacks are not. Misrepresenting test results is a conduct issue,
not just a technical one.

## Sharing your experience

The most valuable community contribution right now is a **recorded run of a real agent** on one
of the scenarios, good or bad, in the transcript format described in
[EVALUATIONS.md](EVALUATIONS.md). Failures are as useful as successes.
