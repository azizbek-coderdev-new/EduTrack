# Upgrade guide — v0.9.1 to v0.9.2

1. Stop Django and Vite with Ctrl+C.
2. Back up `.env`, `db.sqlite3` or PostgreSQL, and `media/`.
3. Extract the v0.9.2 patch into the project root and replace source files. Keep local secrets, database files, media and `frontend/node_modules/`.
4. Install pinned Python dependencies: `py -3 -m pip install -r requirements.lock.txt`.
5. Run `py -3 manage.py migrate` to apply the two new file-validator migrations.
6. Run `py -3 manage.py check`.
7. Run `py -3 manage.py makemigrations --check --dry-run`; this confirms the two migration files match the model state.
8. Run `cmd /c scripts\release-check.cmd`. The script checks dependencies, Django configuration, migration drift, unapplied migrations, all tests, Vite build and static collection.
9. Restart backend and frontend.

## Upload behavior change

Uploads are now checked against basic content signatures. Existing stored files are not automatically re-scanned or modified. New files with an extension that does not match the content are rejected. DOCX/PPTX require a valid ZIP package with expected Open XML entries.

This validation is not antivirus scanning. Public deployment should add a malware scanning/quarantine service before enabling unrestricted user uploads.
