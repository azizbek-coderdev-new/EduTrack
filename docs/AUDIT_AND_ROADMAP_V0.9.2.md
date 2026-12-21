# EduTrack audit and improvement roadmap — v0.9.2

## Audit scope

Reviewed authentication, rate limiting, account identity/data invariants, teacher/student payload privacy, PostgreSQL production configuration, private file delivery, uploaded-file validation, Windows release scripts, CI configuration, documentation accuracy and dependency reproducibility.

## Findings and changes in v0.9.2

### High priority — uploaded file type spoofing

**Finding:** the API previously trusted file extensions while browser-provided MIME types are user-controlled. A renamed executable or arbitrary payload could be stored under a document extension.

**Change:** upload validation now checks file size, extension and basic signature. PDF, PNG, JPEG and legacy OLE files have signature checks. ZIP containers must be parseable; DOCX/PPTX must include their expected Open XML entries. The same validator is attached to Material, Assignment and Submission model fields, so Django admin/model forms cannot silently bypass the API-level checks. Empty files and NUL-containing `.txt` payloads are rejected.

**Remaining limitation:** signature checks are not antivirus scanning and do not guarantee that a document is safe. A production deployment open to public uploads should add malware scanning/quarantine, storage isolation and retention policies.

### High priority — authentication abuse and data integrity (v0.9.1)

- Database-backed HMAC rate-limit buckets for login, registration and password reset.
- Case-insensitive unique non-empty email constraint, with migration preflight for existing duplicates.
- Teacher-facing student payloads omit contact details.
- Partial user saves preserve the role/staff invariant.

### Medium priority — production operations

- PostgreSQL TLS/connect timeout and health checks are configurable.
- Production startup validates secrets, allowed hosts, trusted CSRF origins, SMTP and secure-cookie/HTTPS settings.
- Docker image runs as a non-root user.

### Medium priority — dependency reproducibility

- Python package versions are pinned in `requirements.lock.txt`, but hashes are not included.
- `frontend/package.json` pins direct dependencies; `frontend/package-lock.json` is absent because registry access was unavailable during authoring. Transitive npm dependency resolution can drift until a lockfile is committed.

### Medium priority — authorization and workflow coverage

Existing tests cover three roles, assignment submission/grading, group scoping, materials, attendance, schedule conflicts, notifications, reports and password reset. The v0.9.2 additions cover file-signature mismatch, malformed uploads and model/form validation bypass attempts.

## Current automated test inventory

The repository contains **93 Django test methods** after adding eleven upload validation tests. This count is from source enumeration, not a runtime result. Previous user-confirmed Windows test run was 56/56 on v0.8.0 RC5; the v0.9.2 suite has not yet been run on the user's machine.

## Roadmap

1. **v0.9.2 validation:** run 93 Django tests, React production build, migration drift and both new unapplied migrations on Windows.
2. **v0.9.3 dependency integrity:** generate npm lockfile with `npm install --package-lock-only`, switch CI/Docker to `npm ci`, and consider hash-locked Python requirements.
3. **v0.9.4 upload safety:** add antivirus/quarantine integration, archive expansion limits if archive preview is ever introduced, and safe retention/cleanup.
4. **v0.9.5 observability:** structured application logs, request IDs, error monitoring, metrics and admin audit trail.
5. **v1.0 release:** live PostgreSQL + SMTP + HTTPS deployment, backup/restore rehearsal, accessibility/responsive browser QA, demo account removal and final documentation.

## Release decision

**Not production-ready yet.** v0.9.2 is an audit/feature update. Static source checks can be performed in the authoring environment, but Django runtime, Vite build, Docker build and real PostgreSQL/SMTP/browser checks must be executed in the target environment.
