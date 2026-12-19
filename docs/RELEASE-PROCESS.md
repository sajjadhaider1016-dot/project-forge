# Release process

Releases are cut by the maintainer. Automation prepares and checks everything; publishing always
needs a human decision.

## Versioning

[Semantic Versioning](https://semver.org/). Before 1.0, minor versions (0.x.0) may change CLI
behaviour or schemas; every such change is listed under "Changed" or "Breaking" in
[CHANGELOG.md](../CHANGELOG.md). The evidence schema has its own version (`schema_version`); a
change that makes old evidence invalid bumps it.

## Steps

1. Work through [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md). Every item needs evidence.
2. Update the version in `pyproject.toml` and `src/forge/__init__.py`, and date the changelog
   section.
3. Merge to `main` and wait for all workflows to pass.
4. Tag: `git tag -s vX.Y.Z -m "vX.Y.Z"` and `git push origin vX.Y.Z`.
5. The [`release` workflow](../.github/workflows/release.yml) runs on the tag:
   - builds the sdist and wheel and runs `twine check --strict`,
   - checks the tag matches the version,
   - installs the wheel in a clean virtual environment and runs `forgecheck version`,
     `forgecheck skills validate --strict`, `forgecheck eval run` and `forgecheck bench selftest`,
   - writes `SHA256SUMS` and uploads everything as the `dist` artifact.
   It does **not** publish.
6. Create the GitHub release from the tag, paste the changelog section, attach the `dist`
   files and `SHA256SUMS`.
7. Publish to PyPI (when the package name is settled, see
   [NAME-EVALUATION.md](NAME-EVALUATION.md)): run the `release` workflow manually with
   `publish=true`. The `publish-pypi` job uses PyPI Trusted Publishing (OIDC, no stored token)
   and waits for approval of the `pypi` environment.
8. After release: install from PyPI in a clean environment and run `forgecheck doctor`.

## One-time setup (maintainer)

- Repository settings: create environment `pypi` with required reviewers.
- PyPI: add a trusted publisher for this repository, workflow `release.yml`, environment `pypi`.
- Optional: protect `v*` tags.

## Users verifying a download

```bash
sha256sum -c SHA256SUMS        # Linux
shasum -a 256 -c SHA256SUMS    # macOS
```

PowerShell: `Get-FileHash .\forgecheck-X.Y.Z-py3-none-any.whl -Algorithm SHA256`, then compare
with the line in `SHA256SUMS`.
