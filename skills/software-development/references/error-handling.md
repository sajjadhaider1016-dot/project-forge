# Explicit error handling

- Validate at trust boundaries (HTTP handlers, CLI args, file/env parsing, message consumers). Inside the core, rely on types/invariants.
- Fail with context: include the operation and the identifier (not secrets) — `failed to load report 42: timeout after 5s`.
- Translate low-level errors at layer boundaries (DB error → domain error → HTTP 503) instead of leaking stack traces to users.
- Never `except Exception: pass` / `catch (e) {}`. If ignoring is correct, log at debug with a reason comment.
- Clean up resources (`with`, `try/finally`, `defer`, `using`).
- Timeouts on all network and subprocess calls.
- Idempotency for retried operations (unique keys, upserts).
- Distinguish "not found", "forbidden", "invalid", "conflict", "unavailable" — clients act differently on each.
