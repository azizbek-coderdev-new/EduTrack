# Upgrade v0.9.5 → v0.9.6

- v0.9.6 adds no Django database migrations.
- Back up `.env`, the database and `media/` before replacing application files.
- Extract the v0.9.6 archive over the source tree, preserving `.env`, `db.sqlite3`, media uploads and any generated lockfiles.
- Install Python runtime pins: `py -3 -m pip install -r requirements.lock.txt`.
- Install frontend packages from `frontend/`: use `npm ci` only when a reviewed `package-lock.json` exists; otherwise use `npm install` until the lock bootstrap is completed.
- Run `py -3 scripts/check_dependency_policy.py` and then the regular release-check when the user is ready for runtime testing.
- Generate and commit lockfiles on a network-connected machine using `cmd /c scripts\bootstrap-lockfiles.cmd` before the v1.0 final gate.
