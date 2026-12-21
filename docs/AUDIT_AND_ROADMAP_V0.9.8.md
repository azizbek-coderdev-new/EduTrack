# EduTrack audit and roadmap — v0.9.8

## v0.9.8 scope delivered

| Priority | Finding | Change |
|---|---|---|
| High | DB backups depended on manual operator commands and had no application-level checksum manifest. | Added SQLite online backup and PostgreSQL custom-format `pg_dump`, media archive, manifest, SHA-256, restricted file permissions. |
| High | Restore procedures could overwrite a live system without application confirmation safeguards. | Added checksum verification, explicit environment + CLI confirmation gates, staging extraction, media directory swap and pre-restore DB rollback snapshots. |
| High | Readiness endpoint and logs did not provide a practical operator snapshot. | Added liveness, admin-only operations endpoint and React Tizim holati screen. |
| Medium | Production logs were plain text and had inconsistent correlation metadata. | Added JSON stdout logging with request ID, status and duration, plus credential masking. |
| Medium | Scanner backlog, media disk pressure and repeated failures were not alerted. | Added scheduled operational checks and persistent deduplicated alert/cooldown state with optional SMTP delivery. |
| Medium | Docker backup output had no persistent named volume. | Added `edutrack_backups` volume. |

## Verification completed in authoring environment

- Python AST/bytecode compile of source files.
- Pure-Python backup path, archive-type, size-limit, SHA-256 and retention-selection helper tests.
- React JSX/JavaScript syntax transpilation using TypeScript's parser.
- JSON/YAML/TOML/shell configuration parsing and `bash -n` checks.
- Static review of management command flow, role checks, restore confirmation gates and migration dependencies.

## Not verified here

- Django system checks, migration drift and Django tests: Django is not installed in this authoring runtime.
- Vite production build: frontend packages are not installed in this authoring runtime.
- PostgreSQL `pg_dump`/`pg_restore` round-trip, SQLite Django command round-trip, Docker Compose startup, SMTP alert delivery, ClamAV live probe and actual filesystem restore: runtime integration is not available here.
- Windows runtime QA remains deferred until v1.0.0 feature freeze, per user instruction.

## Required next verification

1. Execute `manage.py check`, migration drift and full Django regression suite on the target Windows environment at v1.0 pre-release.
2. Perform SQLite backup → verify → restore in a disposable copy of the project.
3. Perform PostgreSQL backup → verify → restore in isolated staging; verify rollback dump and media directory rollback.
4. Test empty and large media backups, permission inheritance, interrupted backup cleanup and low disk behavior.
5. Validate email alert cooldown, recovery/resolution and mail-provider rejection behavior.
6. Exercise liveness/readiness through Docker/reverse proxy and confirm log redaction on actual exception paths.
7. Check backup retention, external encryption, off-host copy, restore RPO/RTO and data retention policy with deployment owner.

## Release decision

**v0.9.8 is a development build, not a production-approved release.** Source/static checks do not replace live database, restore, container, SMTP, antivirus and Windows runtime validation.

## Next development priorities

- v0.9.9: product completeness, remaining admin CRUD/search, accessibility/mobile review, data-retention tools and browser E2E.
- v1.0.0: feature freeze, strict dependency locks, full Windows test gate, staging integration and final release documentation.
