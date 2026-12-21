# EduTrack v0.7 — Release hardening and integration readiness

## Delivered

- Added `GET /api/v1/health/` readiness endpoint. It verifies the configured database connection, responds with HTTP 503 on a database error and does not expose the exception to the client.
- Hardened JSON request parsing: JSON arrays, strings, numbers and malformed bodies normalize to an empty object and are handled by ordinary endpoint validation rather than raising attribute errors.
- Added case-insensitive duplicate-email validation for public registration and administrator-created/updated accounts. Registration and admin user creation now run Django model validation before saving and use an atomic save.
- Added GitHub Actions CI for Django checks, migration drift detection, backend tests, React production build and Docker Compose config validation.
- Added Docker image and Compose web health-checks based on the readiness endpoint and bound the host port to `127.0.0.1` by default so public traffic is expected to pass through a TLS reverse proxy.
- Added a React error boundary with a user-safe recovery screen.
- Improved accessibility with a skip link, accessible navigation landmarks, current-page state, mobile menu labels/expanded state, live error/success announcements, visible keyboard focus and reduced-motion support.
- Added `SECURITY.md` and a deployment guide covering secrets, TLS, CSRF, SMTP, demo-account removal, private uploads and backups.
- Updated frontend package version and project documentation to v0.7.0.

## Added endpoint

- `GET /api/v1/health/` — unauthenticated database readiness probe.

## Tests added

- Health endpoint returns a successful database status and no-store headers.
- Health endpoint returns HTTP 503 without disclosing database exception details when the connection fails.
- Public registration safely rejects non-object JSON payloads.
- Public registration rejects duplicate email addresses without creating the attempted account and creates a new public account with the Student role even if a forged elevated role is supplied.
- Administrator user creation rejects duplicate email addresses without creating the attempted account.

## Validation performed in this environment

- Python source compile check: passed.
- JavaScript and Vite config syntax checks: passed.
- React JSX/JS syntax parsing via the globally available TypeScript transpile parser: passed (this is a parser check, not a Vite production build).
- Docker Compose and GitHub Actions YAML syntax via PyYAML: passed (the Docker CLI is not installed, so `docker compose config` was not run).
- `npm view react` failed with `EAI_AGAIN` while resolving `registry.npmjs.org`; no frontend dependencies were installed.
- Django is not installed in this environment; Django tests, `manage.py check`, migrations check and actual API runtime tests could not be run.
- Docker image build and Compose config execution could not be run because the Docker CLI is not installed and image/package registries are unavailable.

Run the automated checks in GitHub Actions or locally on a machine with registry access:

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test --verbosity 2
cd frontend && npm install && npm run build
cd .. && docker compose config --quiet
```

The source is prepared for release validation, but no successful server start, React production build or Docker image build is claimed in this environment.
