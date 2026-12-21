# Upgrade v0.9.2 → v0.9.3

1. Stop Django and Vite processes.
2. Back up `.env`, `db.sqlite3` (or PostgreSQL database) and `media/`.
3. Extract the v0.9.3 source over the existing source directory. Keep `.env`, database files and `media/`.
4. Install the pinned Python dependencies if needed: `py -3 -m pip install -r requirements.lock.txt`.
5. Apply the new audit-table migration: `py -3 manage.py migrate`.
6. Verify model drift: `py -3 manage.py makemigrations --check --dry-run`.
7. Run the complete release suite: `cmd /c scripts\release-check.cmd`.
8. Rebuild and collect static assets if not already done by the release script.
9. Sign in as admin and inspect the new **Faoliyat tarixi** navigation item.

The new version adds one database migration, `api.0001_initial`. The audit middleware records metadata for mutating `/api/v1/` requests only. It does not record request bodies, query strings, credentials, cookies or IP addresses.

Rollback: restore the source backup and database backup together. Do not delete the `api_auditevent` table manually while the v0.9.3 code is active.
