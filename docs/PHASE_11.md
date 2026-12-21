# Phase 11 — Security, privacy and data-integrity audit (v0.9.1)

## Audit plan

1. Review authentication and account lifecycle endpoints for brute-force and abuse controls.
2. Review user serializers for least-privilege personal-data exposure.
3. Review email identity integrity at the application and database layers.
4. Review custom User model invariants during partial saves.
5. Review PostgreSQL connection handling and deployment input validation.
6. Add targeted regression tests and update operations guidance.

## Findings and changes

- **High: no API authentication throttling.** Repeated login attempts were unbounded. Added database-backed HMAC buckets for IP and identity, 8 failed attempts per identity/IP and 24 per IP per 15 minutes. Successful login clears only the identity bucket.
- **High: password-reset email abuse.** Added limits of 3 requests per identity/IP and 10 per IP per hour, while keeping the public response identical to prevent account enumeration.
- **Medium: public registration abuse.** Added limits of 5 requests per identity/IP and 20 per IP per hour.
- **Medium: email uniqueness was application-only.** Added a case-insensitive unique database constraint for non-empty emails and a migration preflight that refuses to silently rewrite existing duplicates.
- **Medium: teacher API payloads exposed student email and phone.** Added minimum student summaries to submission and attendance payloads; admin user management still provides intended contact access.
- **Medium: `User.save(update_fields=...)` could leave `is_staff` inconsistent with `role`.** Updated partial-save behavior and added tests for role/superuser changes.
- **Low: PostgreSQL stale connections and TLS options were not explicit.** Enabled connection health checks, a five-second connect timeout and configurable `DB_SSLMODE`.
- **Low: production validator allowed empty DB identity and CSRF hosts unrelated to allowed hosts.** Added fail-fast validation for DB name/user/host, CSRF host consistency and URL embedded credentials.
- Added a daily cleanup command for throttle records older than two days.

## Test coverage

The repository at v0.9.1 contains 82 Django test methods, including new cases for login throttling, registration and password-reset limits, student contact-data minimization, email case-insensitive uniqueness, and partial role updates.

## Operational notes

Rate-limit keys are HMAC digests and do not store raw IP, username or email values. Behind a reverse proxy, `REMOTE_ADDR` must be set from a trusted proxy configuration; never trust arbitrary client-supplied forwarding headers. Add edge rate limiting for the Django admin login route as defense in depth.

Existing databases with duplicate non-empty email addresses will stop at the new migration and require manual resolution. No account data is automatically rewritten.
