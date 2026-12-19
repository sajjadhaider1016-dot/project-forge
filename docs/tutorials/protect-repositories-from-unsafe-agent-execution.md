# Protecting repositories from unsafe agent execution

Agents run commands. Forge's execution policy is one layer that keeps verification from becoming
a way to delete, publish or deploy by accident. It is not a sandbox, so it is one layer of several.

## What Forge refuses

Every command Forge runs is an argument list (no shell). Before running it, the policy checks it.
Actual output (2026-12-19):

```text
$ forgecheck verify . --cmd -- git push origin main
  [NOT_RUN] custom: git push origin main — blocked by policy: 'git push' can modify the repository or a remote and is blocked
[exit 5]

$ forgecheck verify . --cmd -- rm -rf build
  [NOT_RUN] custom: rm -rf build — blocked by policy: 'rm' is destructive or privileged and is always blocked
[exit 5]

$ forgecheck verify . --cmd -- pip install requests
  [NOT_RUN] custom: pip install requests — blocked by policy: dependency installation ('pip install') is blocked; rerun with --allow-install if intended
[exit 5]
```

Also refused: privilege escalation, publishing (`npm publish`, `twine upload`, ...), git commands
that write, `kubectl apply`, `terraform apply`, cloud CLIs, network tools, and inline code such as
`bash -c` or `python -c`. The full list is in [SECURITY-MODEL.md](../SECURITY-MODEL.md).

## What needs an explicit opt-in

| Action | Opt-in |
|---|---|
| Running any discovered check | `--execute` |
| Running commands defined by the repository (npm scripts, Makefile targets, wrappers) | `--allow-repo-scripts` |
| Installing dependencies in `--cmd` | `--allow-install` |
| Running an agent in the benchmark | `forgecheck bench run --execute` |

Every run has a timeout and an output cap, and output is redacted before it is printed or saved.

## What Forge does not protect against

- Your test suite itself: `--execute` runs project code with your permissions. A malicious test
  can do anything you can.
- The agent: Forge cannot stop an agent from running commands directly in its own shell.
- Anything outside Forge's process.

## Layers that work together

1. **Agent permissions.** Use your agent's approval or permission modes; do not grant blanket
   shell access on machines with credentials you care about.
2. **Isolation.** Run agents and untrusted test suites in a container, VM or disposable cloud
   workspace without production credentials.
3. **Forge policy.** Verification runs through the policy above, and its evidence shows exactly
   what ran.
4. **Review gates.** CI runs Forge with the read-only `GITHUB_TOKEN` on `pull_request`, never on
   `pull_request_target` with contributor code.
5. **Skills.** Forge's skills tell agents never to deploy, publish, push or delete without
   explicit authorization, and to stop and ask.

Read next: [SECURITY-GUARANTEES.md](../SECURITY-GUARANTEES.md) and [THREAT-MODEL.md](../THREAT-MODEL.md).
