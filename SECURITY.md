# Security Policy

## Supported versions

Forge is at 0.1.0 (pre-release). Only the latest commit on `main` receives fixes.

## Reporting a vulnerability

Please report vulnerabilities **privately** through the repository host's private vulnerability
reporting (on GitHub: *Security → Report a vulnerability*). Do not open a public issue for an
unfixed vulnerability. Include the Forge version, platform, the command you ran and, if possible,
a minimal reproduction. Please do not include real secrets in reports; use obviously fake values.

We aim to acknowledge reports within 7 days. This is a volunteer project: there is no bug bounty
and no guaranteed fix time.

## What counts as a vulnerability

- A secret value appearing in Forge output, evidence or reports despite matching a supported pattern.
- `forgecheck verify` running a command its policy should block, running anything without `--execute`,
  or invoking a shell.
- File writes outside the requested destination (path traversal, symlink following).
- Forge making a network connection other than a probe to a target the user named.
- A skill validator bypass that lets prompt-injection text through the strict validator.
- A release verdict of `READY` without a recorded `PASS` for every requirement.

## What Forge does not promise

Forge is **not a sandbox**. `forgecheck verify --execute` runs the project's tests with your
privileges, and those tests can do anything. Forge's secret scanner and review rules are
heuristics; a clean result is not a security audit. See [docs/SECURITY-MODEL.md](docs/SECURITY-MODEL.md)
and [docs/THREAT-MODEL.md](docs/THREAT-MODEL.md).
