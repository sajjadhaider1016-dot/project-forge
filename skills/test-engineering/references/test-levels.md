# Test levels

| Level | Observes | Typical tools (discover, don't assume) | Use when |
|---|---|---|---|
| Unit | One function/class with collaborators replaced | pytest, unittest, Jest, Vitest, node:test, go test, JUnit, xUnit, RSpec | Logic, edge cases, error mapping |
| Integration | Several real components (DB, filesystem, framework) | Same runners + test containers / sqlite / temp dirs | Queries, serialization, framework wiring |
| API | HTTP contract: status, headers, body schema | Framework test client (FastAPI TestClient, supertest, httptest) | Endpoints, auth, validation |
| End-to-end | User journey through UI/CLI | Playwright, Cypress, Selenium, CLI subprocess tests | Critical flows only (slow, brittle) |
| Regression | A previously broken behaviour | Any level | Every bug fix |
| Negative | Invalid input, forbidden access, failures | Any level | Every boundary |
| Security | AuthZ bypass, injection, secrets handling | Any level, local only | Security-relevant code |
| Performance | Latency/throughput/memory under load | pytest-benchmark, k6, Locust, JMH | Only with a stated threshold and a stable environment |

Guidelines:
- Pyramid, not ice-cream cone: most tests at unit/integration level.
- One behaviour per test; descriptive names (`test_export_rejects_user_without_permission`).
- Arrange/Act/Assert; no logic (loops/ifs) in assertions.
- Performance tests report numbers with environment details; never "fast enough" without a threshold.
