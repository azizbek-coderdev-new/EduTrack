# EduTrack v0.9.9 QA report

Date: 2026-12-17  
Build type: development build  
Base: v0.9.8  
Schema migrations: none added in v0.9.9

## Delivered scope

- Administrator update/archive/delete operations for groups, subjects, teaching assignments, schedule entries and group memberships, with admin-only permission gates.
- Group deletion is a soft archive; membership and academic history remain intact.
- Subject and teaching-assignment destructive actions are blocked when linked records would be affected.
- Schedule edits use model validation for group, teacher and room time conflicts.
- Server-side search and bounded pagination for admin groups, subjects, teaching assignments and schedule lists. Legacy list arrays remain available when pagination parameters are omitted.
- React admin controls for search, pagination, edit, archive/reactivation and guarded delete actions.
- Read-only data-retention inventory and an institution-owned data-retention policy template. The inventory performs no deletion.
- Optional Playwright staging tests for group create/search/archive and mobile navigation/keyboard skip-link access.

## Checks executed in the authoring environment

- Python compile: 96/96 source files passed.
- API URL → view reference check: 47/47 passed.
- Django test method source inventory: 153 methods found in Django app packages. This is an inventory only; these tests were not executed here.
- Standalone helper test suite: 21/21 passed.
- E2E test discovery: 2 tests discovered and skipped because staging URL and administrator credentials were not configured.
- React JSX/JavaScript TypeScript parser: 3/3 files passed with zero syntax errors.
- JSON parse: all project JSON files passed.
- Shell syntax: release-check and lockfile bootstrap scripts passed `bash -n`.
- Dependency policy: exact Python and npm direct dependency pins passed. The checker reports warnings because the genuine npm package lock and Python hash lock are not present.
- Full ZIP and patch ZIP integrity: verified with `unzip -t`.

## Not executed / remaining verification

- Django is not installed in the authoring runtime. `manage.py check`, the 153 Django app test methods, migration drift checks and the release-check suite were not run.
- Frontend `node_modules` is absent; the Vite production build was not run. JSX syntax parsing is not a substitute for a production build.
- Playwright browser workflows were not run against a live staging server.
- PostgreSQL, SMTP, Windows, Docker, assistive-technology and full browser E2E validation remain release-gate work.
- `frontend/package-lock.json` and `requirements-hashed.lock.txt` were not fabricated. Generate and review genuine lockfiles on a network-connected machine before the v1.0.0 strict release gate.

## Safe upgrade notes

- v0.9.9 adds no database migration and no new runtime Python/npm dependency.
- Back up `.env`, database and `media/` before updating application files.
- Review `docs/UPGRADE_V0.9.8_TO_V0.9.9.md` and `docs/DATA_RETENTION_POLICY.md`.
- `audit_data_retention` is read-only and does not delete records.
- v0.9.9 is a development build, not a production-approved release.
