# EduTrack production runbook (v0.9.1)

This runbook is for a real deployment. The regular `.env.example` is for local development only. Do not use demo credentials or placeholder secrets in production.

## 1. Prepare production environment

1. Copy `.env.production.example` to `.env`.
2. Generate `SECRET_KEY` with `python -c "import secrets; print(secrets.token_urlsafe(64))"`.
3. Generate a separate database password with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
4. Replace the SMTP host, username, password and sender address with values from your mail provider.
5. Set `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `FRONTEND_BASE_URL` to your real HTTPS domain.
6. Configure a TLS reverse proxy that forwards `X-Forwarded-Proto: https` and the original `Host` header.

The application intentionally refuses to start in production unless it has a non-placeholder secret, PostgreSQL, explicit public hosts, HTTPS settings, a secure proxy header, a production frontend URL, SMTP email delivery and an enabled private ClamAV endpoint (`CLAMAV_ENABLED=True`, `CLAMAV_HOST=clamav`, `CLAMAV_PORT=3310`).

## 2. Validate before starting

```bash
docker compose config --quiet
docker compose build --pull
docker compose up -d
docker compose ps
docker compose logs --tail=200 web
```

The web container runs `manage.py check --deploy`, applies migrations, collects static files and starts Gunicorn. It runs as an unprivileged `edutrack` user. The readiness check includes the forwarded HTTPS scheme so it tests the application behind the same proxy trust configuration without requiring a public network request.

## 3. First administrator and demo data

Create the initial administrator interactively:

```bash
docker compose exec web python manage.py createsuperuser
```

Do not run `seed_demo` in a production environment. Remove or deactivate any demo accounts before exposing a staging or production instance.

## 4. Backups

Use the application backup tool so database and media are packaged with a manifest and SHA-256 checksums:

```bash
docker compose exec -T web python manage.py backup_edutrack
```

The Docker Compose deployment mounts a persistent, service-user-writable `/app/backups` volume. Verify every archive before moving it off-host:

```bash
docker compose exec web python manage.py verify_edutrack_backup /app/backups/edutrack-backup-YYYYMMDDTHHMMSSZ.tar.gz
```

The scheduled retention command defaults to a dry-run. Review output before enabling deletion:

```bash
docker compose exec web python manage.py prune_edutrack_backups
docker compose exec web python manage.py prune_edutrack_backups --execute
```

Retention defaults to 30 days while preserving the newest 30 archives. This command only removes correctly named application backup archives; PostgreSQL pre-restore dumps are kept separately. Configure `EDUTRACK_BACKUP_DIR`, `BACKUP_RETENTION_DAYS`, `BACKUP_RETENTION_MAX_COUNT` and `OPS_BACKUP_MAX_AGE_HOURS` for the deployment. Store verified copies encrypted and away from the application host. A backup is not operationally verified until a restore has been tested in a separate environment.

## 5. Verify deployment

- Confirm `GET /api/v1/health/` returns HTTP 200 through the reverse proxy.
- Confirm the browser uses HTTPS and session/CSRF cookies are Secure.
- Test login, password reset email delivery, file upload/quarantine/scan/download and report exports.
- Run `python manage.py scan_pending_uploads` after the migration so existing uploads are rechecked.
- Confirm the ClamAV signature database is current and the ClamD TCP port is not exposed outside the private Docker network.
- Confirm a user cannot access another group's private files or records.
- Confirm logs do not contain secrets or full password-reset tokens.
- Test a database restore and a media restore before accepting real student records.

## 6. Rollback

Keep the previous image tag and a verified database/media backup. For schema changes, review migration reversibility before deploying. Do not roll back the application across a destructive migration without a tested database restore plan.


## Authentication protection and maintenance

EduTrack stores HMAC-only auth throttle buckets in PostgreSQL. Schedule `python manage.py cleanup_auth_rate_limits` daily. This removes bucket metadata after two days and does not touch user accounts or sessions.

When deploying behind Nginx, Caddy, Traefik or a managed load balancer, ensure the application receives a trustworthy client address in `REMOTE_ADDR`: the proxy must strip user-supplied forwarding headers and set the real client address only from a trusted upstream. Do not make Django trust arbitrary `X-Forwarded-For` values. Also configure edge-level rate limits for `/api/v1/auth/login/`, `/api/v1/auth/password-reset/`, and `/control-room/login/`.


## Audit-log housekeeping

Audit metadata defaults to 180 days. Run `py -3 manage.py prune_audit_events --dry-run` to review old records, then schedule `py -3 manage.py prune_audit_events` daily/weekly with Windows Task Scheduler or cron. `AUDIT_LOG_RETENTION_DAYS` must be 30–3650. Ensure backups and institutional policy align before enabling automated deletion.


## v0.9.8 operations and scheduled backups

Create a backup in the persistent `/app/backups` volume:

```bash
docker compose exec -T web python manage.py backup_edutrack
```

Verify the archive before copying it off-host:

```bash
docker compose exec web sh -lc 'python manage.py verify_edutrack_backup /app/backups/edutrack-backup-YYYYMMDDTHHMMSSZ.tar.gz'
```

Use a separate encrypted off-host destination for long-term retention. The generated SHA-256 checksums detect accidental corruption; they do not encrypt or authenticate the backup. Pause uploads/writes during the backup window when a tightly consistent database/media pair is required. Monitor backup freshness and storage through the admin operations panel and `check_operations`.

Run the operations monitor from a scheduler (for example every 5–10 minutes):

```bash
docker compose exec -T web python manage.py check_operations --fail-on-issues
```

Optional SMTP alerts require `OPS_ALERT_EMAIL_ENABLED=True` and a comma-separated `OPS_ALERT_EMAILS` value. The alert state stores a cooldown so repeated failures do not send an email on every schedule tick. Use the Control Room → Tizim holati panel and `/api/v1/admin/operations/` to inspect service probes, disk space, scan backlog and active alerts. `GET /api/v1/health/live/` is a process liveness probe; `GET /api/v1/health/` remains the DB readiness probe.

### Restore drill

Restore only after stopping web processes, task workers and scheduled jobs. First run `verify_edutrack_backup` on the archive. Set `EDUTRACK_ALLOW_RESTORE=True` only for the restore session, then pass `--confirm-restore`; include `--restore-media` to replace the media directory. SQLite keeps a pre-restore snapshot. PostgreSQL creates a custom-format rollback dump in `pre-restore/` before destructive restore and attempts automatic rollback when `pg_restore` fails. If media activation fails after database restore, the previous database snapshot is restored too. The old media directory is renamed to a `.pre-restore-<timestamp>` sibling and is not automatically deleted. Start the application only after verifying DB and media consistency in staging.
