# Phase 12 — Upload security and release maintainability (v0.9.2)

## Audit findings

1. File upload validation originally trusted suffix alone; browser MIME values cannot be trusted.
2. API-level validation alone would be bypassed by Django Admin ModelForms unless the same validator is attached to model fields.
3. The release scripts checked migration drift but not whether unapplied migrations remained on the local database.
4. README and old QA notes had stale test counts and duplicated/incorrect structure sections.
5. Python package versions were pinned, but npm transitive dependencies remain unlocked without `package-lock.json`.

## Changes implemented

- Moved basic file-signature checks to `config.upload_validation`, a standard-library helper.
- Added Django model validator `validate_learning_upload` to Material, Assignment attachment and Submission attachment fields.
- Added migrations `academics.0005_material_content_validation` and `assignments.0003_attachment_content_validation`; on an RC5 database, the pending v0.9.1 migration `accounts.0002_auth_rate_limit_and_email_ci_unique` is also applied.
- Checks include size limit, empty files, extension allowlist, PDF/PNG/JPEG/OLE signatures, valid ZIP central directory and expected DOCX/PPTX entries, plus NUL-byte rejection for text.
- Added eleven upload/security regression tests across API and model validation.
- Added `migrate --check` to Windows, PowerShell and shell release scripts; release checks now have seven explicit stages.
- Release dependency check now confirms Django, ReportLab, dotenv, psycopg and Pillow imports.
- Bumped source/frontend version to 0.9.2; corrected test counts and documentation.

## Authoring checks completed

- 62 Python source files parse successfully.
- 15 standalone file-validator scenarios passed, including valid PDF/PNG/JPEG/ZIP/DOCX/PPTX, spoofed PDF/PNG/JPEG, malformed ZIP, invalid DOCX structure, unsupported extension, empty/binary text and oversized upload.
- Production configuration validator accepts a valid sample and rejects 9 invalid scenarios.
- Frontend API and Vite configuration JavaScript pass Node syntax checks.
- Docker Compose and CI YAML parse; root VERSION and frontend package version match.
- Source inventory contains 93 Django test methods.

## Not verified here

Django is not installed in this authoring environment; therefore the 93 Django tests, migrations, `manage.py check`, Vite production build, Docker image build, PostgreSQL integration, SMTP delivery and real-browser visual QA were not executed here. The user's confirmed Windows runtime baseline remains v0.8.0 RC5 at 56/56 tests. v0.9.2 must be validated on Windows with `cmd /c scripts\release-check.cmd`.

## Known residual risks

- Signature validation is not malware scanning. Production user uploads should be quarantined and scanned before download.
- Python dependencies are pinned without hashes; npm direct dependencies are pinned but transitive dependencies are not locked until a `package-lock.json` is generated.
- Admin audit trail, log correlation, monitoring, pagination and large-class load testing remain planned.
