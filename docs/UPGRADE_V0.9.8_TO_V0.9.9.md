# Upgrade v0.9.8 → v0.9.9

- v0.9.9 adds no database schema migration.
- Back up `.env`, database, and `media/` before replacing application files.
- Extract the v0.9.9 archive over the source tree, preserving deployment secrets and user data.
- Install Python dependencies from `requirements.lock.txt` if the environment has not been updated.
- Run `py -3 manage.py check` and `py -3 manage.py audit_data_retention`.
- Run the complete Django suite and frontend build when runtime dependencies are available.
- Review `docs/DATA_RETENTION_POLICY.md`; the new inventory is read-only and does not authorize deletion.
- Optional browser smoke testing is documented in `docs/PHASE_19.md`; use a disposable staging database only.
