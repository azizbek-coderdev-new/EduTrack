# Upgrade guide — v0.9.0 to v0.9.1

1. Stop the Django and Vite processes.
2. Back up `.env`, `db.sqlite3` (if using SQLite), and `media/`.
3. Extract the patch ZIP into the project root and replace files. Keep local `.env`, `db.sqlite3`, `media/` and `frontend/node_modules/`.
4. Install the pinned Python set: `py -3 -m pip install -r requirements.lock.txt`.
5. Apply the new account migration: `py -3 manage.py migrate`.
6. Run `py -3 manage.py check`, `py -3 manage.py makemigrations --check --dry-run`, then `cmd /c scripts\release-check.cmd`.
7. If the email uniqueness migration reports duplicates, stop and review duplicate account emails manually. The migration deliberately does not pick which account to rewrite.
8. Schedule `py -3 manage.py cleanup_auth_rate_limits` daily in production.

No frontend application code or endpoint shape was intentionally changed, but teacher-facing submission/attendance student objects no longer include `email` or `phone`.
