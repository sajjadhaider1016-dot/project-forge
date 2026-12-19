# Release Checklist

Every item needs evidence (a CI run link, a command and its output). An item without evidence is
not done. Publishing steps require the maintainer's explicit decision.

## Before tagging

- [ ] `CHANGELOG.md` has a section for the version with the date.
- [ ] Version updated in `pyproject.toml` and `src/forge/__init__.py`; `forge version` shows it.
- [ ] CI green on Linux, Windows and macOS for Python 3.11 and 3.13 (link the run).
- [ ] `clean-install` CI job green (wheel installed into a fresh venv on Linux and Windows).
- [ ] `forge skills validate --strict` PASS for all skills.
- [ ] `forge eval run` PASS; evaluation report attached.
- [ ] `forge scan secrets .` on the repository: findings reviewed (fixtures contain deliberate fake secrets).
- [ ] Every command shown in `README.md` and `docs/` exists (`python skills/documentation-engineering/scripts/check_docs.py . --commands`, then compare with `forge --help`).
- [ ] `docs/COMPATIBILITY.md` and `docs/EVALUATIONS.md` results updated to match what was actually tested.
- [ ] Known limitations reviewed in `README.md`.
- [ ] Third-party GitHub Actions still pinned to reviewed commit SHAs.

## Release (maintainer only)

- [ ] Tag `vX.Y.Z` and push the tag.
- [ ] Build: `python -m build`; inspect the wheel contents.
- [ ] Publish to PyPI (trusted publishing recommended).
- [ ] Create the GitHub release with the changelog section.

## After release

- [ ] `pip install project-forge==X.Y.Z` in a clean environment; run `forge doctor`.
- [ ] `npx skills add sajjadhaider1016-dot/project-forge` installs the skills (if supported).
