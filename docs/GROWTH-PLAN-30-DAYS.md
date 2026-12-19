# 30-Day Growth Plan

A repeatable plan for the month after a release. It aims at people who use Forge twice, not at
stars. Every public post is a draft until the maintainer approves it; nothing is automated, and no
community is posted to more than once per release. Metrics and their sources are in
[GROWTH-METRICS.md](GROWTH-METRICS.md); the baseline there is the starting point.

## Before day 1 (blocking)

- Decide the name (see [NAME-EVALUATION.md](NAME-EVALUATION.md)). Renaming after a launch loses
  links, search ranking and installs.
- Merge the release branch with CI green on Linux, Windows and macOS.
- Run the benchmark with at least one real agent, three runs per task and condition, and publish
  the raw results whatever they show. A launch that says "we measured it" is stronger than one
  that says "we plan to".
- Upload the social preview, enable Discussions, create the labels, pin the contributor
  invitation.

## Week 1: launch to people who feel the problem

| Day | Action | Owner | Check before |
|---|---|---|---|
| 1 | Publish the GitHub release (notes: `launch/release-notes-v0.2.0.md`) | Maintainer | Release checklist passes |
| 1 | Show HN (`launch/hacker-news-submission.md`), then stay to answer for the day | Maintainer | Show HN rules re-read; the "Try" command works from a clean machine |
| 2 | One Reddit post in the most relevant community whose rules allow it | Maintainer | Rules and self-promotion ratio checked |
| 3 | Dev.to article (`launch/devto-article.md`) | Maintainer | All commands in it re-run |
| 4–5 | LinkedIn and X posts | Maintainer | — |
| 1–7 | Answer every issue and comment within 24 hours | Maintainer | — |

## Week 2: remove friction people report

- Turn every install or first-run problem into an issue, fix the top three, and release a patch.
- Add the questions people actually asked to the FAQ, in their words.
- Record where people stopped (traffic "popular content", issues) and improve that page.

## Week 3: give contributors a reason to stay

- Label five real issues `good first issue`, each with the file and the "done when" test.
- Review outside pull requests within 48 hours; credit contributors in the changelog.
- Ask the people who reported benchmark runs if their results may be published.

## Week 4: education and ecosystems

- Publish one tutorial from `docs/tutorials/` as an article, linking back to the repository.
- Submit to curated lists and skill directories only where Forge fits their criteria; one
  submission each.
- Write a short public retrospective: what the numbers in GROWTH-METRICS show, what failed, what
  is next. Set targets for the next 30 days from this data, not before.

## What counts as working

After 30 days, compared with the baseline: install problems trending down, at least one returning
outside contributor, at least one public repository using Forge in CI, and real-agent benchmark
results from more than one agent. Stars are recorded but are not a goal.

## Never

Buying stars, follows or reviews; bots or extra accounts; asking for stars in exchange for
anything; posting the same text to many communities; private messages to strangers; claims the
docs cannot back up.
