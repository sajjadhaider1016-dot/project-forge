# Release notes draft: v0.2.0

Draft for the GitHub release page. Not published. Publish only after the checks in
[docs/RELEASE-PROCESS.md](../docs/RELEASE-PROCESS.md) pass and the maintainer approves.

---

**Project Forge 0.2.0** makes Forge usable inside CI and adds a way to measure agents.

### New
- **CI formats.** `forgecheck report --format junit|sarif|github`. JUnit shows `NOT_RUN` and
  `INCONCLUSIVE` checks as skipped, never as passed. SARIF feeds GitHub code scanning.
- **GitHub Action** (experimental): `uses: sajjadhaider1016-dot/project-forge@v0.2.0` runs
  inspect, verify, scan and review, writes a job summary, and fails on `NOT_READY`.
- **Project configuration** in `forge.toml` or `[tool.forge]`: release requirements, the
  blocking severity and default checks. Configuration can never add commands.
- **`forgecheck bench`**: ten tasks graded by hidden tests, for comparing an agent with and without
  the skills. The harness is self-tested; no real-agent results are included.
- **Three skills**: dependency review, incident investigation, architecture decisions.
- **Windsurf** export target, and detection for Swift, Dart/Flutter, CMake, Terraform and Helm.

### Fixed
- A passing `pytest -q` run was reported `INCONCLUSIVE`. If you used 0.1.0 with pytest, re-run.

### Known limitations
Real-agent results are still missing. Ecosystems beyond Python, Node, Go and Rust are discovered
but their test counts are not parsed. Forge is not a sandbox. See
[KNOWN-LIMITATIONS.md](../docs/KNOWN-LIMITATIONS.md).

Full list: [CHANGELOG.md](../CHANGELOG.md).
