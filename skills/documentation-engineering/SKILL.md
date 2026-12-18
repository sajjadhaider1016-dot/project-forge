---
name: documentation-engineering
description: Writes and audits documentation so it matches the real software - commands, installation, configuration, APIs, environment requirements, architecture, limitations, troubleshooting and security practices - by checking every example against the actual interfaces and running what can be run. Use when writing or updating README/docs, after behaviour changes, or when asked whether docs are accurate.
license: Apache-2.0
metadata:
  author: project-forge
  version: "0.1.0"
---

# Documentation Engineering

## Scope

Accuracy and usefulness of developer- and user-facing docs (README, docs/,
CLI help, API references, changelogs, code comments that document
behaviour).

## Inputs

- The docs to write or audit.
- The real interfaces: CLI `--help`, route definitions, config schema,
  manifests, environment variable reads, tests.

## Workflow

1. **Inventory docs and interfaces.** Run `python scripts/check_docs.py .` to
   find broken relative links, missing referenced files and fenced shell
   commands. List the project's real entry points from discovery.
2. **Check each documented command against reality**: the executable exists
   (manifest `bin`/`scripts`, Makefile target, CLI subcommand in `--help`),
   flags exist, and examples run. Run safe, read-only examples (help, version,
   dry runs); never run documented deploy/publish/destructive commands.
3. **Installation**: follow the install steps in a clean environment when
   possible (fresh virtualenv, temp directory) and record the result per
   platform you could test. Mark untested platforms.
4. **Configuration and environment**: every documented variable is read by
   the code, and every variable the code reads is documented (names, purpose,
   default, required). Never include real values.
5. **APIs**: compare documented endpoints/functions/parameters with route
   definitions or signatures; check examples' request/response shapes against
   tests or schemas.
6. **Architecture, limitations, troubleshooting, security**: make sure they
   describe current behaviour; remove claims that cannot be supported.
7. **Write/repair** using [references/doc-standards.md](references/doc-standards.md).
   Prefer short, copy-pasteable, tested examples. Show real output captured
   from a run (redacted), not invented output.
8. **Report** each discrepancy fixed and each example verified (command +
   exit code), plus what remains unverified.

## Outputs

Updated docs and a docs-accuracy report: verified examples, fixed
discrepancies, unverified items (e.g. "Windows install not tested").

## Safety

- Don't publish docs sites, push or open PRs without explicit authorisation.
- Never paste secrets, internal hostnames or customer data into docs.
- No invented benchmarks, adoption numbers, testimonials, badges or
  compatibility claims.
- Example output must come from a real run or be clearly marked as
  illustrative.

## Verification

- `scripts/check_docs.py` reports zero broken links/references (or each remaining one is explained).
- Every command in README quick start was executed or is listed as not executed with the reason.
- Env var tables match code reads (names only).

## Failure handling

| Situation | Response |
|---|---|
| Documented command doesn't exist | Fix the doc to the real command, or flag the missing feature — never document planned features as available. |
| Example can't be run here (needs cloud/account) | Keep it, label it "not verified in this review", explain prerequisites. |
| Docs and code disagree and intent is unclear | Ask which is correct; don't silently change behaviour to match docs. |

## Examples

**Discrepancy found:** README says `mytool sync --all`; `mytool --help` shows
no `sync` subcommand (added in branch, not merged). Fix: remove the example and
note the feature as planned in ROADMAP.

**Bad:** README claims "Works on Windows, macOS and Linux" when only Linux was
tested.

## References

- [references/doc-standards.md](references/doc-standards.md)
- `scripts/check_docs.py` — relative-link, referenced-file and command-block checker.
