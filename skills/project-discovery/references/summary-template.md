# Architecture summary template

```markdown
## Project: <name>

### Stack (observed)
- <language> — <n> files
- <framework> — evidence: <manifest:key>

### Components
| Path | Role (observed/inferred) | Evidence |
|---|---|---|

### Entry points
- <path or command> — <evidence>

### Build / test / lint (discovered, NOT run)
| Kind | Command | Source | Tool installed? |
|---|---|---|---|

### Git state
- Branch / HEAD:
- Uncommitted changes (preserve): <list or "clean">

### Configuration (names only)
- <VAR_NAME> — where it is read: <file:line>

### Request flow relevant to the task
1. <file:line> …

### Risks
- …

### Unknowns and how to resolve them
- <unknown> — <question/command/file>
```
