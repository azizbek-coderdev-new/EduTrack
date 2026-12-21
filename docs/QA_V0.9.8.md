# EduTrack v0.9.8 QA report

## Static and isolated checks completed in the authoring environment

- Python 3.11 grammar parse and bytecode compilation: **94 source files passed**.
- Django test inventory: **145 test methods present** in the source tree. This is an inventory only; the Django test suite was not executed here.
- Dependency and backup/log utility tests: **21/21 passed** using Python's standard `unittest` runner.
- React JSX transpilation: `frontend/src/App.jsx` and `frontend/src/main.jsx` parsed with zero diagnostics using the installed TypeScript parser.
- `node --check frontend/vite.config.js`: passed.
- JSON manifests/configuration: parsed successfully.
- Docker Compose, GitHub Actions and Dependabot YAML: parsed successfully.
- `bash -n` for release and lockfile bootstrap shell scripts: passed.
- Dependency-policy checker: exact Python and npm direct pins passed; warning-only fallback remains because `frontend/package-lock.json` and `requirements-hashed.lock.txt` are not present.
- Isolated SQLite command-level smoke checks (real sqlite3 and tar operations with minimal Django command/connection shims): database-only backup → verify → restore passed; database + media backup → verify → restore passed; pre-restore SQLite and media snapshots were preserved. This is not a full Django integration test.
- Static review: restore is gated by both `EDUTRACK_ALLOW_RESTORE=True` and `--confirm-restore`; media restore additionally requires `--restore-media`. Archive paths, links, unexpected files, entry counts, size limits and SHA-256 checks are validated. Failed PostgreSQL restore attempts automatic rollback; failed media activation attempts to restore the pre-restore database. Backup retention is dry-run by default and preserves the newest configured archives.
- Docker image creates `/app/backups` with service-user ownership before Compose mounts the persistent volume.

## Not executed

- Django `check`, `makemigrations --check`, migrations and all 145 Django tests: Django is not installed in this authoring environment.
- Full Django-managed SQLite and PostgreSQL application-server backup/restore round-trip; only command-level SQLite smoke tests using real sqlite3/tar operations and minimal framework shims ran here.
- `pg_dump`/`pg_restore` availability and major-version compatibility; automatic rollback behavior has not been exercised against a live PostgreSQL server.
- Vite production build: frontend dependencies are not installed (`vite` unavailable).
- Docker Compose build/start, named backup volume, ClamAV connectivity, SMTP alert delivery, real disk exhaustion and off-host restore rehearsal.
- Windows runtime QA is deferred until the v1.0.0 feature set is complete, as previously requested.

## Operational and backup caveats

- A backup is a sensitive copy of the database and media. Restrict access and store copies off-host; enable encryption at rest in the storage layer. SHA-256 detects accidental corruption but is not a digital signature and does not prove who created the archive.
- Database and media are not captured as one atomic cross-system snapshot. Use a maintenance window or pause writes/uploads when a mutually consistent pair is required.
- A successful command-level checksum check does not replace a periodic restore drill in an isolated staging environment.

## Release status

v0.9.8 is a development build, not a production-readiness certificate. Run the complete Windows release-check and production staging gates before v1.0.0.
