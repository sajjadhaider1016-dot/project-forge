---
title: "\"All tests pass\": making coding agents prove it"
published: false
tags: ai, testing, opensource, devtools
---

# "All tests pass": making coding agents prove it

If you use a coding agent long enough, you will see a confident "all tests pass" that turns out
to mean one of these:

1. **Nothing ran.** The agent planned to run the tests and summarised the plan as the result.
2. **Zero tests ran.** The runner exited 0 because test discovery found nothing.
3. **The failure was "unrelated".** Sometimes true, often not, and there is no record either way.
4. **The output was misread.** Skipped tests were counted as passed.

None of these needs a smarter model to fix. They need a record of what actually happened, kept
apart from what the agent says happened. That is what I built
[Project Forge](https://github.com/sajjadhaider1016-dot/project-forge) to do.

## Five states, not a score

Forge records every check as one of `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT_RUN` or `ERROR`.
Exit code 0 with no recognisable test summary is `INCONCLUSIVE`. A dry run is `NOT_RUN`. Nothing
is averaged into a score, because a score lets three passes hide a failure.

```bash
pip install git+https://github.com/sajjadhaider1016-dot/project-forge.git
forgecheck demo create J && cd unverifiable      # a COBOL program with no tests and no compiler
forgecheck verify . --execute
```

```text
verify: unverifiable
  [NOT_RUN] Discover verification commands — no build/lint/test/typecheck command could be discovered; name one explicitly with: forgecheck verify --cmd -- PROGRAM ARGS...
overall: [NOT_RUN]
```

The agent can still write "the typo fix is trivial, so it works" with `forgecheck note`. The report
shows that sentence under *not verified by Forge*, and the release verdict stays `INCONCLUSIVE`.

## New failure or old failure?

The most useful thing I added came from watching agents argue about red CI. `--baseline` re-runs
the same test command on a `git archive` snapshot of a ref in a temporary directory, then compares
failing test names:

```bash
forgecheck demo create C && cd unrelated-failure
# ...make a change with a bug in it...
forgecheck verify . --check test --execute --baseline HEAD
```

```text
  [FAIL] test: python -m unittest discover -s tests — exit 1 in 0.065s; 1 passed, 2 failed, 0 errors, 0 skipped
  [FAIL] Regression check vs HEAD: python -m unittest discover -s tests — 1 new failure(s) not present in the baseline: test_pricing.PricingTest.test_discount_over_100; pre-existing: test_mailer.MailerTest.test_subject_contains_order_id
```

After fixing the bug, the regression check becomes `PASS`, but the test check stays `FAIL`: the old
failure is real, and Forge will not hide it. If the runner prints only counts and no names, the
regression check is `INCONCLUSIVE` rather than a guess.

## Safety by default

`forgecheck verify` plans first and executes only with `--execute`. It never uses a shell, has
timeouts and output caps, and refuses `git push`, `npm publish`, `kubectl apply`, `terraform
apply`, `rm` and friends. Repository-defined scripts such as npm scripts need an extra
`--allow-repo-scripts`, because they are arbitrary code. Secrets are redacted before anything is
written. It is **not** a sandbox: running a test suite runs that code.

## Skills that point at the tools

The fifteen skills (open Agent Skills format) are the procedural half: systematic debugging,
test engineering, code review, release readiness and so on. They tell the agent to reproduce
before fixing, discover the project's real test tooling, attribute failures, and report what it
could not verify. `forgecheck skills export --agent claude-code` (or `codex`, `gemini-cli`, `cursor`,
`github-copilot`, `windsurf`) installs them where each agent looks.

## What I don't know yet

Whether the skills measurably improve real agents. The CLI is tested on Linux, Windows and macOS,
and there are 20 evaluation scenarios with a transcript grader, but the only transcripts so far are
hand-written examples. There is also a benchmark (`forgecheck bench`): ten small tasks graded by hidden
tests, run with and without the skills. The harness works and is self-tested; I have not published
real-agent numbers yet. If you run it with your agent, `docs/BENCHMARKS.md` explains how. Bad results are as welcome as good ones.

Repository: https://github.com/sajjadhaider1016-dot/project-forge (Apache-2.0)
