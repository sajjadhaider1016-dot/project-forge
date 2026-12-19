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
| Agent behaviour | No evidence yet that the skills improve any real agent's behaviour; bundled transcripts are synthetic. The benchmark (`forgecheck bench`) is built and self-tested, but has no real-agent runs | Experimental |
| Benchmark | 10 small Python tasks, one per category. Too few to generalise from; tasks in other languages are planned | Experimental |
| Manual benchmark runs | With `forgecheck bench prepare`/`grade`, the agent could edit `.git/forge-bench.json`; protected-file digests are taken from the pristine task, but a manual run is only as trustworthy as the person running it | By design |
| Agent integrations | Only the export layout is tested for Claude Code, Codex, Gemini CLI, Cursor, Copilot and Windsurf, plus one `npx skills add` install for Claude Code; no agent has been started to confirm discovery. Continue is unverified | Experimental |
| Isolation | `forgecheck verify --execute` runs project code with your privileges. Forge is not a sandbox | Unsupported (sandbox mode planned) |
| Execution policy | Applies to commands Forge launches, not to what a test suite does internally | By design |
| Secret detection | Regex patterns: custom formats, encoded or split secrets, and git history are missed; plain lowercase words, type annotations and code references (`password: str`, `token = self.token`) are not reported, so a real secret written exactly like a code reference is missed; quoted values are always checked | By design |
| Code review | Line-level heuristics on added lines; no data-flow or semantic analysis; false positives and negatives (rules also match code that only mentions a pattern, such as a test for it) | Experimental |
| Passphrases | A secret made only of plain lowercase words (`correct horse battery staple`) is not detected | By design (too many false positives otherwise) |
| Audit checks | `pip-audit` and `npm audit` contact online vulnerability databases and inspect the installed environment; offline they return `ERROR` | Supported where the tools are installed |
| Framework detection | Only from common manifests (`package.json`, `pyproject.toml`, `requirements*.txt`, `go.mod`, `Cargo.toml`, Maven, Gradle, …) | Supported for listed manifests |
| Ecosystems | Python, Node/TypeScript, Go, Rust, Java/Kotlin, .NET, Ruby, PHP, Swift, Dart/Flutter, C/C++ (CMake), Terraform and Helm are detected and their commands planned; only Python, Node, Go and Rust results are parsed into test counts. See [ECOSYSTEMS.md](ECOSYSTEMS.md) | Mixed: see that page |
| GitHub Action | `action.yml` is tested by simulating its steps locally and by a self-test workflow; it has not run in anyone else's repository yet | Experimental |
| SARIF / JUnit / annotations | Validated against the formats' structure in tests; not yet seen rendered in GitHub's code-scanning UI | Experimental |
| Test result parsing | pytest, unittest, Jest, Go, cargo summaries, JUnit XML, TAP. Other runners give `INCONCLUSIVE` unless you supply JUnit XML | Supported for listed formats |
| Regression attribution | Needs failing test names. Jest names are matched from console `✕` lines; runners that print only counts give `INCONCLUSIVE`. The baseline snapshot lacks untracked files (virtualenvs, `node_modules`) | Experimental |
| "Not confirmed fixed" | Decided from counts: a failing test that disappears while skips rise or runs fall is not called fixed. A skip added in the same change as an unrelated new test (so counts stay equal) is not caught by the comparison; `forgecheck review` still flags the added skip marker | Supported |
| Infrastructure detection | Kubernetes and CloudFormation are recognised from the first 4 KB of YAML/JSON files in `k8s`, `deploy`, `manifests`-style folders or files named `*template*`; manifests elsewhere are not found | Supported for those locations |
| Python "build" check | `compileall` proves syntax only | By design |
| Probes | HTTP GET/HEAD only; no authentication; TLS checks do not verify OCSP/CRL | Supported |
| Windows | Symlink-escape and POSIX permission tests are skipped on Windows; symlink protection is unverified there | Tested (with gaps) |
| Packaging | Not on PyPI yet; install from GitHub. The distribution will be published as `forgecheck` (`project-forge` on PyPI is an unrelated project) | Planned (needs the maintainer to publish) |
| Name | `forge` collides with Foundry's `forge` and ForgeCode's `.forge/`; use `forgecheck` or `python -m forge`. The brand stays Project Forge (decided 2026-12-19) | Mitigated |
| Evidence integrity | Evidence that contradicts itself is rejected, but files are not signed: a careful edit that stays consistent is not detected | Planned (hash chain) |
| Languages in skills | Skills are written in English only | Unsupported |

## Things Forge will never claim

- That software is bug-free because checks passed.
- That a project is secure because a scan found nothing.
- That an agent followed a skill because the skill was installed.
- That an unexecuted or skipped check passed.
