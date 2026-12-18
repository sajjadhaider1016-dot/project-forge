# Pipeline security checklist

- Default token permissions read-only; grant write per job only where needed.
- Pin third-party actions/orbs/images to an immutable digest/commit SHA; review updates.
- Avoid running untrusted PR code with secrets (e.g. GitHub `pull_request_target` + checkout of the PR head).
- Never `echo` secrets; mask variables; avoid `set -x` around secret use.
- Do not interpolate untrusted event data (PR titles, branch names) directly into shell scripts; pass via environment variables.
- Protected branches/environments for deploy jobs; manual approval for production.
- Artifacts: no secrets or `.env` files; set retention; verify provenance for releases.
- Dependency installs use lockfiles; never pipe a downloaded script straight into a shell interpreter.
- Self-hosted runners not used for public repositories' untrusted code.
