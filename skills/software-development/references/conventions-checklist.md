# Conventions checklist (read before writing code)

Look at 2–3 neighbouring files and answer:

- **Layout**: where do similar modules live? One class per file? Barrel/index files?
- **Naming**: casing for files, functions, constants; test naming (`test_x`, `x.test.ts`, `XTest`).
- **Errors**: custom exception types? Result objects? HTTP error helper? Error messages style?
- **Logging**: logger construction, levels, structured fields, what is never logged.
- **Config**: how settings are read (env helper, settings module, DI container).
- **Data access**: repository pattern, ORM sessions, transactions, migrations tool.
- **Types**: strictness level (mypy strict, TS `strict`), use of `any`.
- **Formatting/linting**: configured tools (ruff/black/eslint/prettier/gofmt) — run them only on files you changed if the project does not format globally.
- **Tests**: fixtures/factories, mocking style, test data location, markers.
- **Public API**: exports, versioning, deprecation conventions.
- **Docs**: docstring style, README sections, changelog format.

If the codebase is inconsistent, follow the closest neighbour and mention the inconsistency.
