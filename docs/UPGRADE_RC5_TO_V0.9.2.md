# Upgrade guide — v0.8.0 RC5 to v0.9.2

This path is for an installation based on the RC5 source tree that was previously tested on Windows.

1. Stop Django and Vite with Ctrl+C.
2. Make backups of `.env`, `db.sqlite3` (or PostgreSQL database) and `media/`.
3. Extract the v0.9.2 full-source archive and copy its contents over the existing project root. Choose Replace files, but preserve `.env`, database files, `media/` and `frontend/node_modules/`.
4. Install the pinned backend packages: `py -3 -m pip install -r requirements.lock.txt`.
5. Apply migrations: `py -3 manage.py migrate`.
6. Run `py -3 manage.py check`.
7. Run `py -3 manage.py makemigrations --check --dry-run`.
8. Run `cmd /c scripts\release-check.cmd`.
9. Restart the backend and frontend using the README instructions.

## Migrations applied from the RC5 baseline

- `accounts.0002_auth_rate_limit_and_email_ci_unique`
- `academics.0005_material_content_validation`
- `assignments.0003_attachment_content_validation`

The accounts migration checks for case-insensitive duplicate non-empty email addresses before adding the database uniqueness constraint. If duplicates exist, the migration stops with a clear error and does not rewrite account emails. Resolve duplicates deliberately, back up the database, then retry.

## Upload behavior

New uploads are checked for size, extension and basic content signature at API and Django model/form layers. Existing media files are not automatically rescanned or modified. This is not antivirus scanning; add quarantine and malware scanning before enabling public uploads in production.
