# LinkedIn draft

AI coding agents write code quickly. The weak spot is verification: "all tests pass" too often
means nothing ran, zero tests were collected, or a failure was waved away as "unrelated".

I've released Project Forge, an open-source toolkit for that gap:

• 15 engineering skills (debugging, testing, code review, security, release readiness…) that
  install into Claude Code, Codex, Gemini CLI, Cursor, GitHub Copilot and Windsurf
• a local CLI that runs your project's own checks safely and records what really happened:
  PASS, FAIL, INCONCLUSIVE, NOT_RUN or ERROR, never blended into a score
• regression attribution: which failures did this change introduce, and which were already there?
• a release verdict computed only from evidence; agent claims are shown but never counted

No account, no API key, no data leaves your machine.

It's early (0.1): the CLI is tested on Linux, Windows and macOS, but I haven't yet measured how much
the skills change real agent behaviour. If your team uses coding agents, I'd love a recorded run
or blunt feedback.

https://github.com/sajjadhaider1016-dot/project-forge

#OpenSource #SoftwareEngineering #AIAgents #DeveloperTools #Testing
