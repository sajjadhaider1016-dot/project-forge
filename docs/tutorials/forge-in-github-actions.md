# Forge in GitHub Actions

Goal: every pull request gets a job summary with what really ran, annotations on the diff, and a
failing check when a required check fails or a high-severity finding appears.

## 1. Add the workflow

Create `.github/workflows/forge.yml`, starting from
[examples/ci/github-pull-request.yml](../../examples/ci/github-pull-request.yml):

```yaml
name: forge
on:
  pull_request:
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - run: python -m pip install -e ".[test]"
      - uses: sajjadhaider1016-dot/project-forge@<COMMIT-SHA>
        with:
          checks: test
          baseline: "true"
```

Replace `<COMMIT-SHA>` with a commit you reviewed. `fetch-depth: 0` lets Forge diff and snapshot
the pull request base.

## 2. Start in report-only mode

Add `fail-on: never` for the first week. Read the job summaries; tune `forge.toml` if a
requirement does not fit your project.

## 3. Turn on the gate

Remove `fail-on: never` (the default is `not-ready`). Later, `fail-on: inconclusive` also fails
pull requests where a required check could not run.

## 4. Optional: code scanning

[examples/ci/github-code-scanning.yml](../../examples/ci/github-code-scanning.yml) uploads secret
scan and review findings as SARIF, so they appear in the Security tab and on the diff.

## What it costs

One extra job. Forge itself installs in seconds and has no runtime dependencies; the time is your
own test suite, twice when `baseline` is on.

Reference: [CI-INTEGRATION.md](../CI-INTEGRATION.md).
