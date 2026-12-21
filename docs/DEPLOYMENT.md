# EduTrack deployment guide

## Local development

Use the Windows PowerShell or Linux instructions in the project README. For local development, SQLite is supported and email delivery defaults to the console backend.

## Production with Docker Compose

1. Copy `.env.production.example` to `.env`. The regular `.env.example` is for local development only.
2. Generate a strong key: `python -c "import secrets; print(secrets.token_urlsafe(64))"`.
3. Replace every placeholder in `.env`. Set `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `DB_PASSWORD`, `FRONTEND_BASE_URL`, `CSRF_TRUSTED_ORIGINS` and SMTP settings. Production startup also requires `CLAMAV_ENABLED=True`, `CLAMAV_HOST=clamav`, `CLAMAV_PORT=3310` and `CLAMAV_TIMEOUT=5`. Production startup fails closed if secrets, PostgreSQL, SMTP, HTTPS or malware scanning settings are incomplete. Compose enables `SECURE_SSL_REDIRECT`; start it only behind a correctly configured TLS reverse proxy.
4. Configure a TLS reverse proxy that forwards `X-Forwarded-Proto: https`. Configure the proxy to pass the public host and forward traffic to `127.0.0.1:8000`.
5. Validate and start the application with `docker compose config --quiet` and `docker compose up --build -d`. The container runs `manage.py check --deploy` before migrations. The app process uses an unprivileged Linux user.
6. Inspect logs with `docker compose logs -f web` and health with `docker compose ps`.
7. Create the first production administrator with `docker compose exec web python manage.py createsuperuser`; do not keep demo accounts active.
8. Configure database and media backups before accepting real student data.

The Compose file and Docker image health check use the readiness endpoint. Compose binds the Django port to loopback so the app is not directly exposed to the public network. A reverse proxy on the same host can access it. The web container starts only after PostgreSQL and the ClamAV daemon are healthy. ClamD's port is available only on the private Compose network and must not be published to the internet. The web container becomes healthy only after Django can query the database.

## CI pipeline

`.github/workflows/ci.yml` runs on pushes, pull requests and manual dispatch. It installs backend dependencies, runs `manage.py check`, verifies there are no uncommitted model migrations, executes the Django test suite, installs frontend dependencies and runs `vite build`. It validates the Compose configuration and builds the production Docker image. The CI workflow does not deploy automatically.

## Health endpoint

`GET /api/v1/health/` is a readiness probe. HTTP 200 means Django can reach its configured database. HTTP 503 means the dependency is unavailable. The response intentionally does not disclose credentials, hosts or exception details.

## Before opening the service publicly

- Rotate all demo passwords or remove demo accounts.
- Verify that uploaded material and submission files are downloaded only through the permission-checked endpoints and only when `scan_status=CLEAN`.
- Check ClamAV signature updates and scanner health; retry quarantined files with `python manage.py scan_pending_uploads`.
- Verify SMTP reset messages and the production frontend URL.
- Test backup restoration, not just backup creation.
- Check that HTTPS, secure cookies, allowed hosts and CSRF trusted origins match the deployed domain.


## Release verification

Run `scripts/release-check.ps1` on Windows or `scripts/release-check.sh` on Linux/macOS to execute backend system checks, migration drift checks, the Django test suite, the React production build, and static collection. The current source package is a release candidate until these runtime checks and a browser smoke test pass. See `docs/TESTING_REPORT.md` and `docs/RELEASE_READINESS.md`.


See also: `docs/PRODUCTION_RUNBOOK.md` for backup, restore verification and rollback procedures, and `docs/PRODUCTION_SECURITY.md` for fail-fast configuration requirements.
