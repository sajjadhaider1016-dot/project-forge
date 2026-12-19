# Configuration

Forge works without configuration. A project can set its release gate and default checks in
`forge.toml` at the project root, or in a `[tool.forge]` table in `pyproject.toml`. If both exist,
`forge.toml` wins and a warning says so.

```toml
# forge.toml
[release]
require = ["test", "lint", "secrets", "review"]
block_on = "high"

[verify]
checks = ["test", "lint"]
```

The same in `pyproject.toml`:

```toml
[tool.forge.release]
require = ["test", "secrets", "review"]

[tool.forge.verify]
checks = ["test"]
```

## Keys

| Key | Values | Default | Used by |
|---|---|---|---|
| `release.require` | non-empty list of: `test`, `build`, `lint`, `typecheck`, `regression`, `secrets`, `review`, `http`, `dns`, `tls` | `test`, `secrets`, `review` | `forgecheck report --release` |
| `release.block_on` | `critical`, `high`, `medium`, `low` | `high` | `forgecheck report --release`: findings at this severity or worse make the verdict `NOT_READY` |
| `verify.checks` | non-empty list of: `test`, `build`, `lint`, `typecheck` | all discovered | `forgecheck verify` when no `--check` is given |

Unknown sections and keys are ignored with a warning. Invalid values (an empty list, an unknown
requirement, a non-list) are a usage error (exit code 2), so a typo never silently weakens the gate.

## Precedence

Command-line flags win over configuration, which wins over built-in defaults:

| Setting | Flag | Config | Default |
|---|---|---|---|
| Release requirements | `--require test,lint` | `release.require` | `test,secrets,review` |
| Blocking severity | `--block-on medium` | `release.block_on` | `high` |
| Checks to run | `--check test` (repeatable) | `verify.checks` | all discovered kinds |

`forgecheck report` reads the configuration of the project given by `--project DIR` (default: the
current directory).

## Why configuration cannot add commands

Configuration lives in the repository, and the repository is untrusted input: a pull request
can change it. So configuration can only **choose among** behaviour that is built in. It cannot:

- add a command to run (use `forgecheck verify --cmd -- PROGRAM ARGS` on the command line instead),
- point Forge at files outside the project,
- turn on execution, repository scripts or dependency installation,
- set an empty requirement list (that would make every release `READY`).

A pull request can still *weaken* the gate, for example by setting `block_on = "critical"`. To
make that visible, every release verdict records the effective policy and its source:

```text
Policy (forge.toml: release.require, --block-on): requires test, lint; findings of severity high or worse block.
```

and the JSON verdict has a `policy` object with `require`, `block_on` and `source`. Teams that
need a fixed gate should pass `--require` and `--block-on` in CI, where the flags win.

Symlinked configuration files are ignored, and a `forge.toml` larger than 256 KiB is rejected.
