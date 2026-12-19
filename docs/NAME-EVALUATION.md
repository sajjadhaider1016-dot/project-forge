# Name evaluation: is "Project Forge" / `forge` the right name?

Prepared 2026-12-19 for the maintainer's decision. **Nothing has been renamed.** This is not legal
advice: a trademark search by a qualified person is recommended before any public launch.

## Findings

| # | Conflict | Evidence (checked 2026-12-19) | Impact |
|---|---|---|---|
| 1 | **ForgeCode**, an AI coding agent, installs a binary called `forge` | [tailcallhq/forgecode README](https://raw.githubusercontent.com/tailcallhq/forgecode/main/README.md): "run `forge`"; it also uses a `.forge/` skills directory | Same audience (AI coding agents), same command name. Installing both breaks one of them, and search results for "forge AI coding agent" point to ForgeCode |
| 2 | **Foundry** (Ethereum toolkit) ships a widely used `forge` binary | Foundry's documentation (book.getfoundry.sh) | Command collision for every Solidity developer |
| 3 | The PyPI name **`project-forge` is taken** by an unrelated templating tool (version 0.6.0, May 2025) | `https://pypi.org/pypi/project-forge/json` returns callowayproject/project-forge | Forge **cannot be published to PyPI under its current distribution name**. Today it installs only from GitHub |
| 4 | "Forge" is a crowded product name in developer tools | Laravel Forge (forge.laravel.com), Atlassian Forge (developer.atlassian.com/platform/forge), Electron Forge (electronforge.io), Forgejo, SourceForge, Minecraft Forge | Poor search discoverability; possible trademark friction in software |
| 5 | PyPI `forge` and `forge-cli`, and npm `forge`, are taken | registry lookups returned 200 | No short registry name is available |

## Decision (2026-12-19)

The maintainer chose **option A**: the brand, repository and docs stay "Project Forge"; the PyPI
distribution is `forgecheck`. Version 0.2.0 installs `forgecheck` as a command next to `forge` and
`project-forge`, so nothing that works today breaks. Whether to deprecate `forge` later is open.

## Options

### A. Keep the brand, rename the package and primary command (smaller change)

- PyPI distribution: `forgecheck` (available on PyPI and npm as of 2026-12-19).
- Primary command: `forgecheck`; keep `forge` and `project-forge` as aliases for one release
  with a deprecation notice, then keep only `forgecheck` and `project-forge`.
- Repository, docs and "Project Forge" brand unchanged.
- Cost: low. Benefit: PyPI publishing becomes possible and the command collision is avoidable.
- Remaining problem: the brand still competes with ForgeCode and other Forges in search.

### B. Full rename to a distinct name (best for discoverability)

- Example: **Evidencegate** (`evidencegate` is free on PyPI and npm as of 2026-12-19), which says
  what the product does: an evidence gate between an agent's claim and a merge or release.
  Other names checked and free on both registries: `attestor-cli`, `verity-cli`. Several
  candidates (`agentproof`, `proofgate`, `shipproof`) are already taken on PyPI.
- Rename the GitHub repository (GitHub redirects the old URL, so existing links and clones keep
  working), the package, the command, the action reference and the docs.
- Cost: higher, one-time; launch materials need rewriting. Benefit: a searchable, defensible,
  collision-free identity before the first public launch, when renaming is cheapest.

### C. Keep everything

- Cost: none now. Risk: cannot publish to PyPI as `project-forge`; users hit command collisions;
  search visibility stays low. Not recommended for a public launch.

## Recommendation

Decide **before** publishing to PyPI or announcing. If the goal is broad adoption, option B gives
the clearest, most searchable identity; option A is the smallest change that unblocks PyPI. In
both cases check trademarks and register the new package name early (an empty placeholder upload
is discouraged by PyPI; publish the first real release instead).

## Migration plan (A or B)

1. Maintainer chooses the name and checks trademarks.
2. One pull request: `pyproject.toml` name and scripts (keep old command as an alias with a
   warning), docs, README, action metadata, examples, launch drafts; tests updated.
3. For B: rename the GitHub repository in Settings (redirects are automatic); update the social
   preview.
4. Configure PyPI Trusted Publishing for the new name and environment `pypi`, then run the
   `release` workflow with `publish=true` and approve it.
5. Announce the name in the changelog; keep the alias for at least one minor release.
