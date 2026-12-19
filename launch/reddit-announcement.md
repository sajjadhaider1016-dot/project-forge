# Reddit draft

Pick **one** subreddit where tools like this are on-topic and self-promotion is allowed, and read
its rules and sidebar first. Candidates (check current rules; many restrict self-promotion or
require a weekly thread): r/ChatGPTCoding, r/ClaudeAI, r/LocalLLaMA (only if relevant), r/Python
(Showcase flair / weekly thread rules). Do not post to r/programming unless its current rules
allow project announcements.

**Title:** I built an open-source CLI that makes coding agents prove their tests actually ran (and tells new failures from old ones)

**Body:**

Problem I kept hitting: my agent says "all tests pass" and either nothing ran, zero tests were
collected, or it "fixed" a failure that was already there before its change.

Forge is a local CLI plus 15 Agent Skills (installs into Claude Code, Codex, Gemini CLI, Cursor,
Copilot, Windsurf):

```
forgecheck verify . --execute --baseline HEAD
  [FAIL] test: ... 1 passed, 2 failed
  [FAIL] Regression check vs HEAD: 1 new failure: test_pricing...test_discount_over_100;
         pre-existing: test_mailer...test_subject_contains_order_id
```

- Never counts "not run" or "0 tests" as passing
- Refuses push/publish/deploy/rm; plans before running anything
- Redacts secrets from everything it writes
- Release verdict from evidence only; agent claims are listed as unverified

Python stdlib only, Apache-2.0, no account or API key.
Repo: https://github.com/sajjadhaider1016-dot/project-forge

Limitations: skills not yet evaluated with real agents (help wanted!), heuristic scanners, not a sandbox.
