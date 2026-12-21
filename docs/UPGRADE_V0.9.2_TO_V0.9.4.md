# Upgrade v0.9.2 to v0.9.4

This path includes the v0.9.3 audit trail and the v0.9.4 audit-retention command.

1. Stop Django and Vite with Ctrl+C.
2. Back up `.env`, the SQLite database or PostgreSQL database, and `media/`.
3. Extract the v0.9.4 full package or v0.9.2-to-v0.9.4 patch over the project root. Preserve local secrets and data.
4. Install the exact Python dependencies if needed: `py -3 -m pip install -r requirements.lock.txt`.
5. Apply the one new migration introduced after v0.9.2: `py -3 manage.py migrate` (creates `api.0001_initial`).
6. Run `py -3 manage.py check`, `py -3 manage.py makemigrations --check --dry-run` and `py -3 manage.py migrate --check`.
7. Run `cmd /c scripts\release-check.cmd`. The current source should report 105 Django tests, followed by a successful Vite build and static collection.
8. Preview audit cleanup with `py -3 manage.py prune_audit_events --dry-run`. Do not schedule deletion until the candidate count has been reviewed against institutional retention policy.

v0.9.4 adds no additional database migration beyond `api.0001_initial` from v0.9.3. The audit-retention command defaults to 180 days and can be configured with `AUDIT_LOG_RETENTION_DAYS` (30–3650 days).

Rollback: restore the source backup and database backup together. Do not manually drop the audit table while v0.9.4 code is running.
