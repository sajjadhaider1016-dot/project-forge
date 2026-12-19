# Known Limitations

This page is the single list of what Forge does not do, or does only partly. If you find a
limitation that is not listed, please open an issue: an undocumented limitation is a bug.

## Status vocabulary

| Status | Meaning |
|---|---|
| **Tested** | Exercised by automated tests or CI on the stated platforms, with results you can inspect |
| **Supported** | Tested, and we will treat regressions as bugs |
| **Experimental** | Implemented and partly tested; behaviour may change; not proven in real use |
| **Planned** | Not implemented; on the [roadmap](../ROADMAP.md) |
| **Unsupported** | Not implemented and not planned |

## Product limitations

| Area | Limitation | Status |
|---|---|---|
| Agent behaviour | No evidence yet that the skills improve any real agent's behaviour; bundled transcripts are synthetic | Experimental |
| Agent integrations | Only the export layout is tested for Claude Code, Codex, Gemini CLI, Cursor, Copilot | Experimental |
| Isolation | `forge verify --execute` runs project code with your privileges. Forge is not a sandbox | Unsupported (sandbox mode planned) |
| Execution policy | Applies to commands Forge launches, not to what a test suite does internally | By design |
| Secret detection | Regex patterns: custom formats, encoded or split secrets, and git history are missed; plain lowercase words are not reported | By design |
| Code review | Line-level heuristics on added lines; no data-flow or semantic analysis; false positives and negatives | Experimental |
| Framework detection | Only from common manifests (`package.json`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `Cargo.toml`, Maven, Gradle, …) | Supported for listed manifests |
| Test result parsing | pytest, unittest, Jest, Go, cargo summaries, JUnit XML, TAP. Other runners give `INCONCLUSIVE` unless you supply JUnit XML | Supported for listed formats |
| Regression attribution | Needs failing test names. Jest names are matched from console `✕` lines; runners that print only counts give `INCONCLUSIVE`. The baseline snapshot lacks untracked files (virtualenvs, `node_modules`) | Experimental |
| Python "build" check | `compileall` proves syntax only | By design |
| Probes | HTTP GET/HEAD only; no authentication; TLS checks do not verify OCSP/CRL | Supported |
| Windows | Symlink-escape and POSIX permission tests are skipped on Windows; symlink protection is unverified there | Tested (with gaps) |
| Packaging | Not on PyPI; install from GitHub | Planned |
| Name | `forge` collides with Foundry's `forge` and ForgeCode's `.forge/`; use `project-forge` or `python -m forge` | Open decision |
| Evidence integrity | Evidence files are not signed; a person or agent with write access can edit them | Planned (hash chain) |
| Languages in skills | Skills are written in English only | Unsupported |

## Things Forge will never claim

- That software is bug-free because checks passed.
- That a project is secure because a scan found nothing.
- That an agent followed a skill because the skill was installed.
- That an unexecuted or skipped check passed.
