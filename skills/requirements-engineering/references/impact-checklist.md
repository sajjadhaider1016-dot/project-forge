# Impact checklist

Answer each with yes / no / unknown and evidence.

## Security and privacy
- Does the change touch authentication, authorisation, sessions or tokens?
- Does it accept new user input (forms, query params, files, headers)? Validation rules?
- Does it store or transmit personal data? Retention and access?
- Does it add a dependency or external service call? Data sent to it?
- Could it log sensitive values?

## Data and migration
- Schema change? Backfill required? Reversible (down migration)?
- Data format change visible to other services, files or caches?
- Behaviour during rolling deploy when old and new versions run together?

## Compatibility
- Public API/CLI/config change? Versioning or deprecation path?
- Supported platforms/browsers/runtime versions affected?

## Operations
- New environment variables or secrets (names, not values)?
- New background jobs, cron, queues? Failure and retry behaviour?
- Health checks, metrics, alerts needed?

## Product
- Accessibility (keyboard, screen reader, contrast) for UI changes.
- Documentation and changelog updates.
- Feature flag or staged rollout needed?
