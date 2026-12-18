# Roadmap

Priorities are ordered. Nothing here is implemented yet unless it says so.

## Next (0.2)

1. **Run CI on Windows and macOS** and fix what it finds. CI is configured but has never run.
2. **Real agent evaluations.** Record transcripts for scenarios A–J with at least two agents,
   several runs each, with and without the skills; publish raw transcripts and counts.
3. **Agent integration tests** for each agent in [COMPATIBILITY.md](COMPATIBILITY.md): confirm
   discovery and activation, record versions.
4. **Name.** "forge" collides with Foundry's `forge` binary and ForgeCode's `.forge/` directory.
   Decide on a distinct distribution and command name before the first public release.
5. **Publishing** to PyPI and making the repository installable with `npx skills add`
   (needs the maintainer's decision and credentials).

## Later

- Native packaging where it adds value: Claude Code plugin, Codex plugin, Gemini/Antigravity
  extension manifests — following each vendor's documented format.
- JUnit XML output from `forge verify` so CI systems can display results.
- More review rules and language-aware parsing (Python `ast`) to cut false positives.
- Optional integration with established scanners (e.g. reading SARIF from tools the user already
  runs) instead of growing Forge's own heuristics.
- Signed evidence (hash chain) so tampering with evidence files is detectable.
- A `forge verify --sandbox` mode delegating to an OS sandbox where one is available.

## Not planned

Dashboards, hosted services, accounts, paid AI integrations, automatic deploy/publish/push, a
skills marketplace (the existing `skills` CLI covers that).
