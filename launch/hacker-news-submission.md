# Show HN draft

Read first: https://news.ycombinator.com/showhn.html and https://news.ycombinator.com/newsguidelines.html
(Show HN must be something people can try; no marketing language; the title should be plain.)

**Title:** Show HN: Forge – make AI coding agents prove their tests actually ran

**URL:** https://github.com/sajjadhaider1016-dot/project-forge

**First comment (by the author):**

I kept seeing coding agents report "all tests pass" when the suite never ran, when zero tests
were collected, or when they had quietly decided a failure was "pre-existing". Forge is my attempt
at the boring fix: a small local CLI plus a set of Agent Skills.

- `forgecheck verify` plans first and runs the project's own test/build/lint commands only with
  `--execute`, under a deny policy (no push, publish, deploy or rm). Results use five states.
  Exit 0 with no recognisable test summary is INCONCLUSIVE, not PASS.
- `--baseline HEAD` re-runs the tests on a `git archive` snapshot and separates new failures from
  old ones, without touching your working tree.
- Evidence is schema-validated JSON with secrets redacted; `forgecheck report --release` gives
  READY/NOT_READY/INCONCLUSIVE, and agent notes never change it.

It's Python, standard library only, Apache-2.0. CI covers Linux/Windows/macOS on 3.11–3.14.

What it is not: proof that the skills make agents better. I have not run real-agent evaluations
yet; the repo has a transcript format and grader if anyone wants to try. Also not a sandbox.

Try: `pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git && forgecheck demo create B`

Feedback I'd value most: false positives in `forgecheck review`, and test runners whose output it
fails to parse.
