# Security review checklist

## Secrets
- No credentials in source, configs, tests, CI files, Dockerfiles, notebooks.
- `.env`, `*.pem`, `id_*`, `credentials*` ignored by git.
- Secrets loaded from environment/secret manager; not logged; not in error messages.

## Authentication
- Password hashing with a slow KDF (argon2, bcrypt, scrypt), never plain/MD5/SHA1.
- Session cookies: `Secure`, `HttpOnly`, `SameSite`; rotation on login; expiry.
- Tokens: signature verified, `alg` pinned, expiry checked, audience/issuer checked.
- Rate limiting / lockout on login and reset endpoints.

## Authorisation
- Every route has an explicit policy; default deny.
- Object-level checks (user owns resource / same tenant) on reads *and* writes.
- Admin functions separated and audited.

## Input validation and injection
- Schema validation at boundaries (types, ranges, lengths).
- SQL via parameters/ORM; dynamic identifiers via allow-lists.
- Subprocess with argument arrays; no shell interpolation.
- Templates auto-escape; no raw HTML from users.
- File paths: resolve and confirm inside the allowed root; reject `..`.
- URLs fetched server-side: allow-list hosts; block link-local/metadata IPs (SSRF).
- No `pickle`/`yaml.load`/Java native deserialisation of untrusted data.
- XML parsers with DTD/entity resolution disabled.

## Dependencies
- Lockfile committed; versions pinned; no install scripts from unknown sources.
- Audit tool results recorded (or NOT_RUN with reason).

## Configuration and deployment
- Debug off in production; detailed errors not shown to users.
- CORS not `*` with credentials.
- Security headers (CSP, HSTS, X-Content-Type-Options, frame protection).
- Containers run as non-root; minimal base image; no secrets baked into images.

## Logging
- No tokens, passwords, full card numbers, or unnecessary PII.
- Security events logged (login failures, permission denials) with correlation ids.
