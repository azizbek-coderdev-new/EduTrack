# Upgrade v0.9.3 to v0.9.4

1. Back up `.env`, database and `media/`.
2. Replace source files with the v0.9.4 patch; keep `.env`, database and uploaded media.
3. Install locked Python dependencies if needed: `py -3 -m pip install -r requirements.lock.txt`.
4. Run `py -3 manage.py check`.
5. Run `cmd /c scripts\release-check.cmd`.
6. Preview expired audit records: `py -3 manage.py prune_audit_events --dry-run`.
7. After reviewing the count and institutional retention policy, schedule `py -3 manage.py prune_audit_events`.

No database migration is required for v0.9.4.
