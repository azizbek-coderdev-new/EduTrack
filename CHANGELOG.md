## 1.2.0 — 2026-12-21

- Added course topics, multiple-choice quizzes, assignment comments and monthly student progress.
- Added PDF course certificates and a weekly calendar for lessons and deadlines.
- Added appearance and language preferences, plus opt-in email and Telegram delivery queues.
- Added development diagnostics, learning workflow tests and refreshed the README.

## 1.0.0-rc1 — 2026-12-17

- Froze product scope for the first major release candidate; no database migration or runtime dependency added.
- Added dependency-free source/ZIP release artifact checks for version parity, private data leakage, unsafe paths, duplicate members and symlinks.
- Added artifact policy regression tests and integrated the checks into CMD, PowerShell and POSIX release scripts.
- Added Windows smoke CI and a strict v1.0.0 tag gate that blocks release without genuine npm/Python hash lockfiles.
- Extended opt-in Playwright checks for the admin operations dashboard and optional Student/Teacher admin-access denial.
- Added detailed release plan, sign-off, upgrade and rollback documentation.
- This is not production-approved; runtime and production integration gates remain mandatory.

## 0.9.9 — 2026-12-17

### Admin product completeness
- Added administrator update/archive/delete routes for groups, subjects, teaching assignments and schedule entries.
- Group DELETE is a soft archive/reactivation workflow; it preserves memberships and academic records.
- Subject and teaching-assignment removal is blocked when academic records depend on them; schedule editing re-runs model conflict validation.
- Added admin-only group-membership removal without deleting attendance, grades, submissions or files.
- Added server-side search and bounded pagination for group, subject, teaching-assignment and schedule lists while preserving legacy list responses.
- Updated React admin screens with search, pagination, edit controls, archive status and safe destructive-action confirmations.

### Data lifecycle, accessibility and browser QA
- Added `audit_data_retention`, a read-only age/count inventory; it never deletes learning records.
- Added an institution policy template explaining review, legal holds, backup expiry and controlled cleanup.
- Added optional Playwright staging smoke tests for admin group create/search/archive, mobile navigation and keyboard skip-link access.
- Improved action labels and responsive table management controls.
- No database migration or new runtime application dependency was added. Optional E2E tooling is pinned separately in `requirements-e2e.txt`.

### Verification status
- Django runtime checks/tests and Vite production build still require an environment with application/frontend dependencies installed. Windows runtime validation remains deferred until the v1.0.0 feature freeze, as requested.

## 0.9.8 — 2026-12-17

### Backup, restore and operations
- Added SQLite online backup and PostgreSQL custom-format backup with a manifest and SHA-256 integrity metadata.
- Added backup verification with path traversal, symlink, special-file, duplicate-entry and uncompressed-size checks.
- Added guarded restore with explicit environment/CLI confirmation, SQLite rollback snapshot, PostgreSQL pre-restore dump and staged media restore; failed PostgreSQL or media activation attempts automatic database rollback.
- Added JSON stdout logging with request correlation, HTTP status, duration and credential redaction.
- Added liveness/readiness probes and an admin-only operations API/React page.
- Added scheduled health checks for database, ClamAV, media writeability, disk capacity, quarantine backlog and audited mutating API errors.
- Added persistent operational alert state and optional SMTP notifications with cooldown.
- Added Docker persistent backup volume with restricted service-user ownership, backup freshness/capacity alerts, and a dry-run-first 30-day/30-archive retention command.
- Updated release-check/CI smoke tests for backup create, verify and retention dry-run.
- No new Python or npm runtime dependency was added.

## 0.9.7 — 2026-12-17

- Added fail-closed ClamAV INSTREAM scanning for materials, assignment attachments and student submissions.
- Added per-file quarantine states and metadata; downloads remain locked until an explicit clean scan result.
- Existing uploaded files are quarantined by additive migrations and can be reprocessed with `scan_pending_uploads`.
- Added admin scan status filters and manual rescan actions.
- Added ClamAV production settings validation and a private-network ClamAV service to Docker Compose.
- Updated API serializers, React materials/assignments/submissions screens and server-rendered download links to respect scan state.
- Windows runtime QA remains deferred until the v1.0.0 feature set is complete, as requested.

# Changelog

## 0.9.6 — 2026-12-17

### Dependency integrity and build reproducibility
- Added a frontend lockfile bootstrap workflow based on `npm install --package-lock-only`, then `npm ci`.
- Added Python direct dependency input manifest and a hash-lock generation workflow using pip-tools.
- Added a dependency policy checker for exact direct pins, lockfile consistency and strict release requirements.
- Added CI checks for `pip-audit` and `npm audit`.
- Added weekly Dependabot monitoring for pip, npm, Docker and GitHub Actions.
- Updated Docker builds to prefer `npm ci` and `pip install --require-hashes` when verified lockfiles are present.
- Added npm project policy settings and maintenance-script regression tests.

### Known lockfile bootstrap requirement
- The source package does not include `frontend/package-lock.json` or `requirements-hashed.lock.txt` because this build environment cannot resolve the npm/PyPI registries. They must be generated from a network-connected development environment using `scripts/bootstrap-lockfiles.cmd` or `scripts/bootstrap-lockfiles.sh`, reviewed, and committed before declaring fully reproducible dependency installation.
- Existing Python `requirements.lock.txt` and all direct npm package versions remain exact-pinned. CI reports a warning and uses the pinned manifest fallback until the generated lockfiles are committed.
