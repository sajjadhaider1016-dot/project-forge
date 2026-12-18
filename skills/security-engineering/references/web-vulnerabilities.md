# Common web vulnerabilities (defensive reference)

| Class | Look for | Remediation |
|---|---|---|
| Broken access control / IDOR | `get(id)` without owner/tenant filter | Scope queries by current principal; central policy checks |
| Injection (SQL/NoSQL/command) | String-built queries/commands with request data | Parameterised queries; argv arrays; allow-lists |
| XSS | `innerHTML`, `dangerouslySetInnerHTML`, `|safe`, `v-html` with user data | Auto-escaping; sanitiser for rich text; CSP |
| CSRF | Cookie-authenticated state changes without token/SameSite | CSRF tokens; SameSite=Lax/Strict; check Origin |
| SSRF | Server fetches user-supplied URLs | Host allow-list; deny private/link-local ranges; no redirects to internal |
| Path traversal | `open(base + user_path)` | Resolve, then verify within root |
| Insecure deserialisation | pickle, Java serialization, `yaml.load` | Safe formats; signed payloads |
| Security misconfiguration | Debug on, default creds, verbose errors | Hardened config per environment |
| Vulnerable components | Outdated deps with advisories | Update; pin; monitor |
| Auth failures | Weak hashing, no lockout, long-lived tokens | Strong KDF; MFA; short tokens + refresh |
| Sensitive data exposure | Secrets/PII in logs, URLs, client bundles | Redaction; keep secrets server-side |
| Open redirect | `redirect(request.args["next"])` | Allow-list relative paths |

Classification aligns loosely with the OWASP Top 10 categories; consult the current OWASP publication for authoritative definitions.
