# Documentation standards

## README minimum
1. What it is and the problem it solves (2-3 sentences).
2. Status/limitations (alpha? supported platforms actually tested?).
3. Install (exact commands per platform; prerequisites with versions).
4. Quick start (copy-paste, real output).
5. Usage/reference links.
6. Configuration (env var names, defaults).
7. Contributing, security reporting, license.

## Style
- Task-oriented headings ("Run the tests"), imperative steps.
- One command per code block when users must copy them; show the prompt only in output blocks.
- Use platform tabs or separate blocks for PowerShell vs POSIX shells where syntax differs (env vars, paths, line continuation `\` vs `` ` ``).
- State versions and dates for anything that changes (tested agent versions, API versions).
- Link to source of truth instead of duplicating long references.

## Accuracy rules
- Every claim of support/compatibility needs a test or explicit "untested".
- Output samples are captured from real runs and redacted.
- Deprecations: say what replaces it and when it will be removed.
