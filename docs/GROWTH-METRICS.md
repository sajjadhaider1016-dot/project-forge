# Growth Metrics

What we measure to know whether Forge is useful, how we measure it without invading anyone's
privacy, and the baseline. Forge itself collects **no telemetry** and never will by default.

## Baseline (2026-12-19, day of publication)

Read from the GitHub API on 2026-12-19, a few hours after the repository was made public.

| Metric | Value |
|---|---|
| Stars | 0 |
| Forks | 0 |
| Watchers | 0 |
| Views (14 days) | 0 |
| Clones (14 days) | 0 |
| Open issues | 3 (Dependabot pull requests) |
| External contributors | 0 |
| Recorded real-agent transcripts | 0 |

No targets are set yet: a target before a month of data would be a guess. Revisit after 30 days.

## What we track and why

| Indicator | Why it matters | Source | Privacy |
|---|---|---|---|
| Unique cloners, visitors | Discovery | GitHub traffic API (14-day window; aggregate only) | Aggregate, provided by GitHub |
| Install success | Onboarding quality | Issues tagged `bug` + `installation`; CI clean-install job | No collection from users |
| Repeat usage | Real usefulness | Voluntary reports in Discussions; repositories that commit `.forge-evidence/` or reference Forge in CI (public code search) | Only public, voluntary signals |
| External contributors, merged PRs, issues resolved, time to first response | Community health | GitHub API | Public data |
| Skills used | Which skills matter | Voluntary transcripts; issue/discussion mentions | Voluntary |
| Evaluation results | Whether skills work | `forgecheck eval grade` on recorded transcripts | Contributors choose what to publish |
| Documentation engagement | Which docs help | GitHub traffic "popular content" | Aggregate |

## Not tracked

Personal data, IP addresses, per-user activity, anything from inside users' repositories. No
analytics scripts, no phone-home from the CLI.

## Collecting the numbers

```bash
gh api repos/sajjadhaider1016-dot/project-forge --jq '{stars:.stargazers_count,forks:.forks_count}'
gh api repos/sajjadhaider1016-dot/project-forge/traffic/views
gh api repos/sajjadhaider1016-dot/project-forge/traffic/clones
gh api repos/sajjadhaider1016-dot/project-forge/traffic/popular/paths
```

Traffic data needs push access and covers only 14 days, so record it at least every two weeks.
Stars are tracked but not treated as a goal.
