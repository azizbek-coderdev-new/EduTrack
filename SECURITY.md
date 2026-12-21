# Security policy — EduTrack

## Supported versions

Security fixes are applied to the latest maintained project version on the `main` branch.

## Reporting a vulnerability

Do not publish credentials, private student information, uploaded coursework, or exploitable details in a public issue. Contact the project maintainer privately and include a concise reproduction, affected endpoint, expected impact, and any safe proof of concept.

## Deployment checklist

- Replace `SECRET_KEY` with a randomly generated secret.
- Set `DEBUG=False` and configure `ALLOWED_HOSTS`.
- Use PostgreSQL and a strong database password for production.
- Serve the application only through HTTPS; configure the reverse proxy to forward `X-Forwarded-Proto: https`.
- Set `CSRF_TRUSTED_ORIGINS` to the exact HTTPS origins.
- Configure SMTP credentials through environment secrets, not source control.
- Remove or rotate all demo accounts and passwords before public deployment.
- Keep uploaded media on persistent storage and use the authorized download endpoints; do not expose the media directory as a public static directory.
- Back up the database and uploaded media before upgrades.
- Monitor `/api/v1/health/` and application logs without exposing secrets.


## Audit log privacy

- The activity log stores request ID, authenticated actor (when available), HTTP method, API path and response status only.
- Request bodies, passwords, reset tokens, cookies, authorization headers, raw IP addresses and query strings are never stored in the audit table.
- Authentication routes are excluded to reduce credential and identity metadata collection.
- The audit feed is administrator-only and paginated. Protect database backups because audit events can contain user IDs and internal API paths.
- Add a documented retention period appropriate to the institution's policy before production use; do not expose audit tables to students or teachers.


## Audit retention and privacy

Audit events contain only actor reference, HTTP method, API path, response status, request ID and timestamp. They never store request bodies, query strings, credentials, cookies, tokens or client IP addresses. Default retention is 180 days (`AUDIT_LOG_RETENTION_DAYS`, allowed 30–3650 days). Preview deletion with `py -3 manage.py prune_audit_events --dry-run`; execute only after reviewing institutional retention requirements.

## Archive uploads

ZIP, DOCX and PPTX uploads are checked for package structure and bounded by entry count, total uncompressed size and compression ratio. These checks reduce resource-exhaustion risk but do not scan for malware. Production deployments should still use quarantine and an antivirus/content-disarm pipeline before files are distributed to users.

## Dependency and supply-chain checks

- Direct dependency versions must remain exact-pinned.
- Generate and commit `frontend/package-lock.json` and `requirements-hashed.lock.txt` with `scripts/bootstrap-lockfiles.cmd` or `scripts/bootstrap-lockfiles.sh`; never fabricate package integrity hashes.
- CI runs `npm audit --audit-level=high` and `pip-audit` against runtime and lock-tool manifests.
- Dependabot monitors pip, npm, Docker and GitHub Actions weekly.
- Before a final release, `scripts/check_dependency_policy.py --strict` and `scripts/release-check-final.cmd` must pass.
- Until both real lockfiles are present, CI/Docker emit a warning and use exact-version manifest fallbacks; this is not the final reproducible-install state.
