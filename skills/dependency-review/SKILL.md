---
name: dependency-review
description: Review a project's dependencies and configuration for supply-chain and reproducibility risk - missing lockfiles, unpinned or URL/git dependencies, install-time scripts, committed secrets files, and risky version changes in a diff. Use when adding, upgrading or auditing dependencies, when a build breaks after an upgrade, or before a release.
license: Apache-2.0
metadata:
  author: project-forge
  version: "0.2.0"
---

# Dependency and Configuration Review

## Scope

What a project pulls in and how it is configured: manifests, lockfiles,
version ranges, install-time hooks, and configuration files that may hold
secrets. This skill reports risk with evidence. It does not install, upgrade
or remove anything.

## Inputs

- The repository (read-only).
- Optionally a diff or base ref when reviewing an upgrade.

## Workflow

1. **Inventory.** Run `python scripts/dep_inventory.py PATH` (stdlib only) or
   read the manifests yourself. Record each ecosystem, manifest and lockfile.
2. **Reproducibility.** A manifest without its lockfile, or a lockfile that
   is in `.gitignore`, means two installs can resolve different versions.
   Note ranges such as `*`, `latest`, `>=` without an upper bound.
3. **Provenance.** Flag dependencies installed from URLs, git repositories or
   local paths; they bypass registry checks and may change without a version
   bump.
4. **Install-time code.** Flag `preinstall`/`install`/`postinstall` scripts in
   `package.json` and `setup.py` files that run code at install. They execute
   with the installing user's permissions.
5. **Configuration.** Flag committed `.env`, key, certificate or credential
   files. Report the file and variable **names**, never values.
6. **Upgrades in a diff.** For each changed version, note major-version
   jumps, removed packages still imported, and lockfile changes with no
   manifest change (or the reverse). Read the changelog of a major upgrade
   before calling it safe.
7. **Known vulnerabilities.** Run the ecosystem's audit tool only if it is
   already installed and the user agrees to network access (`pip-audit`,
   `npm audit`, `cargo audit`, `govulncheck`). Record the exact command and
   its result. Absence of a tool means "not checked", not "no
   vulnerabilities".
8. **Report** with [references/review-checklist.md](references/review-checklist.md):
   findings by severity with file evidence, what was not checked, and
   suggested remediations.

## Outputs

A dependency review with file:line evidence, the inventory JSON, and any
audit tool output (redacted).

## Safety

- Never run `npm install`, `pip install`, `bundle install` or similar to
  "check something" unless the user explicitly asks. Installing runs
  third-party code.
- Never print secret values from configuration files; name the variable.
- Do not upgrade or pin dependencies as part of a review; propose changes.

## Verification

- Every finding cites the manifest, lockfile or config file and line.
- Audit tools that were not run are listed as NOT_RUN.

## Failure handling

| Situation | Response |
|---|---|
| Unknown ecosystem | Report the manifest as unreviewed; do not guess semantics. |
| Audit tool needs network and it is not allowed | Mark vulnerability scanning NOT_RUN and say why. |
| Lockfile too large to read | Review the manifest and the diff of the lockfile only; say so. |

## Examples

**Good:** "`package.json:14` installs `left-pad` from `git+https://...#main`:
unpinned branch reference; pin a commit or publish a version. `npm audit`
was not run (no network permission)."

**Bad:** "Dependencies look fine." (no inventory, no evidence, unchecked
areas not stated).

## References

- [references/review-checklist.md](references/review-checklist.md)
- `scripts/dep_inventory.py` - read-only inventory of manifests, lockfiles and risk flags.
