---
name: deployment-engineering
description: Prepares and verifies deployments without performing them unasked - checks build artifacts, runtime configuration (environment variable names only), container setup, health endpoints, DNS, TLS, HTTP status and logs, and runs post-deployment verification. Use when preparing a release for deployment, when a deployed service is unhealthy, or when asked to confirm a deployment worked.
license: Apache-2.0
compatibility: Network probes (forgecheck probe / scripts/healthcheck.py) need access to the target; everything else is local.
metadata:
  author: Sajjad Haider
  version: "0.1.0"
---

# Deployment Engineering

## Scope

Pre-deployment readiness checks and post-deployment verification. The agent
does **not** deploy, publish, migrate production data or change
infrastructure unless the user explicitly authorises that specific action.

## Inputs

- Target environment name and URLs/hosts the user names.
- Build/deploy configuration (Dockerfile, compose, manifests, platform config).
- Expected version/commit and health endpoint path.

## Workflow

1. **Inventory deployment config**: Dockerfile/compose, Kubernetes/Helm,
   platform files (Procfile, `fly.toml`, `vercel.json`, `netlify.toml`,
   serverless config), CI deploy jobs. Note which environment each targets.
2. **Runtime configuration by name only**: list required environment
   variables from code (`os.environ`, `process.env`, config loaders) and env
   templates. Compare with what the target documents as set. Never read or
   print values. See [references/config-and-env.md](references/config-and-env.md).
3. **Build artifact check**: build locally if the user wants (`forgecheck verify
   --execute --check build`), confirm the artifact/image tag matches the
   intended commit.
4. **Container review** (if present): non-root user, pinned base image,
   healthcheck, exposed ports, no secrets in layers/ARGs.
5. **Pre-deploy checklist** ([references/deploy-checklist.md](references/deploy-checklist.md)):
   migrations and their order, feature flags, rollback plan, monitoring.
   Hand the actual deploy command to the user unless they explicitly
   authorised you to run it.
6. **Post-deploy verification** against user-named targets:
   - `forgecheck probe dns <host>`
   - `forgecheck probe tls <host>`
   - `forgecheck probe http https://<host>/health --expect-status 200 --contains <marker> --evidence-out .forge-evidence/health.json`
   - Add `--expect-header Strict-Transport-Security` (or other required
     headers) and `--expect-final-url <url>` when redirects matter.
   - `python scripts/healthcheck.py <url> --retries 5` when Forge is absent.
   - Report five facts separately: requested, command executed, provider
     accepted, endpoint reachable, application healthy. An exit code of 0
     proves only the second.
   - Confirm the served version (a `/version` endpoint, response header or
     build info) equals the intended commit.
7. **Logs**: ask the user for (or read, if they have given access) startup
   and runtime logs; redact before quoting; look for crash loops, config
   errors, failed migrations.
8. **Report** each check as PASS/FAIL/INCONCLUSIVE/NOT_RUN with evidence.

## Outputs

Deployment readiness report or post-deploy verification report with probe
evidence, configuration-name gaps, and explicit unverified items.

## Safety

- **Never deploy, roll back, scale, restart, migrate production data, change
  DNS or rotate certificates without explicit authorisation** for that action
  and environment. Forge's command runner blocks common deploy/infra CLIs by
  default for this reason.
- Probes are read-only (GET/HEAD) and only against targets the user named.
- No load testing or vulnerability scanning of production.
- Environment variable values and secrets are never printed or stored.

## Verification

- Health checks recorded with status code, latency and timestamp.
- DNS and TLS results recorded (expiry, hostname match).
- Served version matches the intended commit, or the mismatch is reported.
- Anything not checked (other regions, background workers) is listed.

## Failure handling

| Situation | Response |
|---|---|
| Health endpoint 5xx | Report FAIL with status/body snippet; check logs; recommend rollback per the plan — the user decides. |
| Timeout from this machine | INCONCLUSIVE (local network vs. service can't be distinguished); suggest checking from another vantage point. |
| Missing environment variable | Name it and where it is read; do not invent a value. |
| TLS expires soon / hostname mismatch | FAIL with dates; recommend renewal; do not change certificates yourself. |
| No health endpoint exists | Recommend adding one; verify the main page/API root instead and mark coverage as partial. |

## Examples

**Good post-deploy report:**
```
DNS   api.example.com → 2 A records                         PASS
TLS   valid until 2027-02-10 (54 days), TLSv1.3             PASS
HTTP  GET /health → 503 "db unavailable" in 120 ms          FAIL
Version: unknown (no /version endpoint)                      NOT_RUN
Next: check DATABASE_URL is set in the production environment (name only); logs requested.
```

**Bad:** "Deployment successful!" after running the deploy command, with no probe.

## References

- [references/deploy-checklist.md](references/deploy-checklist.md)
- [references/config-and-env.md](references/config-and-env.md)
- `scripts/healthcheck.py` — HTTP health check with retries (stdlib).
