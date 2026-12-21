# Upgrade v0.9.9 → v1.0.0

## Candidate status

The `1.0.0-rc1` candidate introduces release engineering, CI, documentation and opt-in E2E changes only. It adds no Django model migration and no runtime Python/npm dependency. It is not production-approved until the v1.0.0 final release gate passes.

## Safe upgrade sequence

1. Stop web workers and scheduled jobs before changing source files.
2. Take and verify a database + media backup. Store a protected copy outside the host.
3. Keep `.env`, `db.sqlite3` (for SQLite development), PostgreSQL credentials, `media/`, `backups/` and any locally generated dependency lockfiles. Do not extract a source archive over these files.
4. Extract the `edutrack-v1.0.0-rc1` source archive over the application source directory, or apply the patch only to a confirmed v0.9.9 tree.
5. Install dependencies from the reviewed lockfiles when available. Until they are present, use the exact version pins in `requirements.lock.txt` and `frontend/package.json`; this fallback is not hash-reproducible.
6. Run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `python manage.py migrate --check`, the full Django test suite and the frontend build.
7. Start in staging first. Verify login and role workflows, PostgreSQL, SMTP, ClamAV, backup/restore and operations alerts before production cutover.

## Rollback

- Stop all web workers and scheduled tasks.
- Restore the source tree from the exact v0.9.9 release artifact.
- Restore the database and media from the verified pre-upgrade backup if any data/schema change occurred during cutover.
- Verify readiness, role-based access and file downloads before reopening traffic.

Do not restore a production database into an unisolated developer environment. The v1.0.0-rc1 candidate itself introduces no schema migration, but a restore rehearsal is still mandatory before production approval.
