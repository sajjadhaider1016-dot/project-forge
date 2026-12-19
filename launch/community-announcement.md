# Community announcement (draft)

For GitHub Discussions (Announcements) when 0.2.0 is released. Not posted.

---

**Forge 0.2.0: CI output, a GitHub Action and a benchmark**

Thanks to everyone who has tried Forge. 0.2.0 is about using it where decisions are made:

- `forgecheck report --format junit|sarif|github` so your CI shows Forge's results natively.
- An experimental GitHub Action that fails a pull request on `NOT_READY`.
- `forge.toml` to set which checks a release needs.
- `forgecheck bench`, so we can measure agents with and without the skills instead of guessing.

One fix matters if you use pytest: passing `pytest -q` runs were reported `INCONCLUSIVE` in
0.1.0. Please re-run.

What we don't have yet: real-agent benchmark results. If you can run one agent on the ten tasks,
please share the raw files. That single contribution would tell us more than anything else.

Release notes: (link after publishing) · Limitations: docs/KNOWN-LIMITATIONS.md
