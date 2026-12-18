# Writing testable requirements

## Patterns (EARS-style)

| Type | Pattern | Example |
|---|---|---|
| Ubiquitous | The `<system>` shall `<response>`. | The API shall return JSON with `Content-Type: application/json`. |
| Event-driven | When `<trigger>`, the `<system>` shall `<response>`. | When a login fails 5 times in 10 minutes, the system shall lock the account for 15 minutes. |
| State-driven | While `<state>`, the `<system>` shall `<response>`. | While maintenance mode is on, write endpoints shall return 503 with `Retry-After`. |
| Unwanted behaviour | If `<condition>`, then the `<system>` shall `<response>`. | If the upload exceeds 10 MB, then the API shall return 413 and store nothing. |
| Optional feature | Where `<feature>`, the `<system>` shall `<response>`. | Where SSO is enabled, the login page shall hide the password form. |

## Replace vague words

| Vague | Testable replacement |
|---|---|
| fast | p95 latency < 300 ms for 100 concurrent requests on the staging dataset |
| secure | requires authentication; enforces `reports:read`; input validated against schema X |
| scalable | handles 10× current peak (from metrics) without error-rate increase |
| user-friendly | task completed in ≤ 3 steps; error messages name the field and the fix |
| robust | on database timeout returns 503 within 2 s and logs a correlation id |

## Acceptance criteria checklist

- Happy path, boundary values (0, 1, max, max+1), empty input, invalid input.
- Permission denied path.
- Concurrency/idempotency where state changes (double submit, retries).
- Persistence: what is stored, for how long, who can read it.
- Observability: what is logged (without secrets/PII), metrics, alerts.
