# Release Checklist

Every item needs evidence (a CI run link, a command and its output). An item without evidence is
not done. Publishing steps require the maintainer's explicit decision.

## Before tagging

- [ ] `CHANGELOG.md` has a section for the version with the date.
- [ ] Version updated in `pyproject.toml` and `src/forge/__init__.py`; `forge version` shows it.
- [ ] CI green on Linux, Windows and macOS for Python 3.11 to 3.14 (link the run), including the `github-action` workflow.
- [ ] `clean-install` CI job green (wheel installed into a fresh venv on Linux and Windows).
- [ ] `forge skills validate --strict` PASS for all skills.
- [ ] `forge eval run` PASS; evaluation report attached.
- [ ] `forge bench validate` and `forge bench selftest` PASS.
- [ ] `forge scan secrets .` on the repository: findings reviewed (fixtures contain deliberate fake secrets).
- [ ] Every command shown in `README.md`, `docs/` and `examples/` exists (`python scripts/check_cli_docs.py`) and links resolve (`python skills/documentation-engineering/scripts/check_docs.py . --exclude=evals/fixtures`).
- [ ] `docs/COMPATIBILITY.md` and `docs/EVALUATIONS.md` results updated to match what was actually tested.
- [ ] Known limitations reviewed in `README.md`.
- [ ] Third-party GitHub Actions still pinned to reviewed commit SHAs.

## Release (maintainer only)

- [ ] Tag `vX.Y.Z` and push the tag. The `release` workflow builds, checks and smoke-tests the
      wheel and uploads it with `SHA256SUMS` as an artifact. It publishes nothing.
- [ ] Inspect the artifact (wheel contents, checksums).
- [ ] Publish to PyPI: run the `release` workflow manually with `publish=true` and approve the
      `pypi` environment. The distribution name is `forgecheck`
      (decided 2026-12-19; see [NAME-EVALUATION.md](NAME-EVALUATION.md)). Create the PyPI project with
      trusted publishing for this repository first.
- [ ] Create the GitHub release with the changelog section and attach `SHA256SUMS`.

## After release

- [ ] `pip install <package-name>==X.Y.Z` in a clean environment; run `forge doctor`.
- [ ] `npx skills add sajjadhaider1016-dot/project-forge` installs the skills (if supported).
