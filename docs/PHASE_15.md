# Phase 15 — EduTrack v0.9.5

## Goals

Improve scalability, privacy, file validation and developer/release ergonomics without changing the user-facing core workflow.

## Implemented

1. Admin analytics now performs monthly counts in grouped queries and computes grade average/distribution in SQL; it no longer materializes all graded score rows in Python.
2. Every `/api/v1/` response receives private no-store cache headers and `Vary: Cookie`.
3. Student attendance history and notifications support bounded pagination while preserving legacy response shape when pagination is not requested. The React attendance page now sends pagination parameters; the grades summary displays the total result count rather than the current page count.
4. React retries a write only when the 403 response is a non-JSON CSRF rejection page; JSON permission denials are not retried. Error objects retain `X-Request-ID` for debugging.
5. React list loading uses monotonically increasing request IDs so stale requests cannot overwrite newer search/page results.
6. PNG/JPEG validation uses Pillow image format/dimension checks and `verify()`; malformed images with forged signatures are rejected. ZIP/DOCX/PPTX validation limits archive entry count, total expanded size and compression ratio to mitigate ZIP-bomb resource exhaustion.
7. UTF-16/UTF-32 text is detected with BOMs while binary/control-heavy content remains rejected.
8. Auth throttle cleanup deletes records in bounded transactions and supports configurable `--batch-size` validation.
9. Stale audit/auth cleanup now rechecks the timestamp in the actual delete query, preventing a concurrently refreshed rate-limit bucket or retained audit row from being removed after batch selection.
10. Student attendance prefetching now uses a filtered `Prefetch` for active memberships, reducing unnecessary related-row loading.
11. Release scripts run `pip check`; CI applies/checks migrations, runs safe maintenance dry-runs and collects static assets.

## Database migrations

v0.9.5 adds 11 query-performance indexes across five additive migrations:

- `accounts.0003_user_role_name_index` on `(User.role, last_name, first_name)`.
- `accounts.0004_user_joined_date_index` on `User.date_joined`.
- `assignments.0004_assignment_submission_query_indexes` on assignment teaching/status/due-date filters and submission assignment/status/date and student/status/graded-date filters.
- `assignments.0005_submission_status_submitted_date_index` on `(Submission.status, submitted_at)` for monthly graded-submission analytics.
- `academics.0006_learning_query_indexes` on schedule day/start time, material teaching/date, announcement group/date, and attendance teaching/date and student/date.

The migrations add indexes only; they do not modify or delete user/learning records.

## Test inventory

130 Django test methods are present in source. Runtime execution is intentionally deferred until the v1.0.0 feature set is complete, as requested by the user. Standalone upload validation cases were run in the authoring environment, including valid PNG/JPEG/PDF/ZIP/DOCX, malformed PNG/JPEG/ZIP, extension/content mismatch, UTF-16/UTF-32 text, empty/oversized upload, binary text rejection and high-compression ZIP rejection (15/15 cases passed). Two regression tests also cover cleanup races where a rate-limit bucket or audit event becomes recent after batch selection.

## Known follow-ups

- Generate and commit `frontend/package-lock.json` when npm registry access is available; do not fabricate package integrity hashes.
- Add malware scanning/quarantine for public deployment.
- Complete PostgreSQL, SMTP, HTTPS, Docker, backup/restore and browser E2E rehearsal at v1.0.0 release preflight.
