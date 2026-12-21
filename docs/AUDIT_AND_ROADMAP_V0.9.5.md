# EduTrack audit and improvement roadmap — v0.9.5

## Audit scope

The review covered Django models, API views and middleware, authentication/rate limiting, upload validation, cleanup commands, query patterns, React data loading, dependency declarations, migrations, CI and deployment documentation. The user explicitly requested that Windows runtime tests be deferred until the v1.0.0 feature set is complete. The 130 Django test methods below are source inventory only, not an executed result.

## Findings addressed in v0.9.5

| Priority | Finding | Change |
|---|---|---|
| High | Admin analytics could materialize large grade histories in Python and issue repeated month count queries. | SQL-side `Avg`/filtered `Count`, grouped monthly queries and supporting indexes. |
| High | Private API responses were not uniformly marked uncacheable. | Middleware adds `private, no-store`, `Pragma: no-cache` and `Vary: Cookie` to `/api/v1/`. |
| High | PNG/JPEG signature-only checks could accept malformed image data. | Pillow verifies the actual image format, dimensions and image structure. |
| High | ZIP-family files could be compressed disproportionately or contain an excessive number of entries. | Entry-count, total expanded-size and compression-ratio bounds for ZIP/DOCX/PPTX. |
| High | File type checks could be bypassed when using Django Admin/model forms if validation existed only in API code. | Shared model/form validators are used across upload paths. |
| Medium | UTF-16/UTF-32 text files could be incorrectly treated as binary. | BOM-aware decoding for UTF-16/UTF-32 and rejection of control-heavy binary content. |
| Medium | Student attendance/notification lists and some other records could grow without bounded client pagination. | Bounded pagination and React page/search state handling. |
| Medium | Grade averages and attendance roster construction caused avoidable memory/query work. | SQL aggregation and filtered `Prefetch` for active memberships. |
| Medium | A concurrent login/audit write could refresh a cleanup target after candidate selection. | Cleanup delete queries recheck `updated_at`/`created_at` inside the actual delete filter. |
| Medium | A stale React response could overwrite a newer search/page result. | Monotonic request sequencing ignores stale responses. |
| Medium | A normal JSON 403 permission denial could trigger an unnecessary CSRF retry. | Retry is limited to non-JSON CSRF rejection responses. |
| Medium | API errors were harder to trace across logs and browser support reports. | `X-Request-ID` is surfaced in API error objects. |
| Medium | Auth cleanup could process large result sets in an unbounded transaction. | Bounded cleanup batches and dry-run support. |
| Medium | CSV exports could consume excess memory and formula-like values could be interpreted as spreadsheet formulas. | Streaming CSV output, formula escaping and private/no-store download headers. |

## Database changes

v0.9.5 adds 11 query indexes in five additive migrations:

- `accounts.0003_user_role_name_index`
- `accounts.0004_user_joined_date_index`
- `assignments.0004_assignment_submission_query_indexes`
- `assignments.0005_submission_status_submitted_date_index`
- `academics.0006_learning_query_indexes`

They add indexes only and do not rewrite or delete learning records. A normal `manage.py migrate` applies only migrations not already recorded in the target database.

## v0.9.5 source/utility verification

- 130 Django test methods exist in the source tree. Runtime execution is deferred to the v1.0.0 final pre-release gate, as requested.
- 74 Python files parse successfully.
- React JSX/JavaScript files parse successfully with the TypeScript parser.
- CSS, JSON and YAML configurations parse successfully.
- Internal migration dependencies resolve and app/frontend versions both report 0.9.5.
- 15 standalone upload-validator utility cases passed, including malformed image files, mismatched image extensions, UTF-16/UTF-32 text, invalid ZIP and a high-compression ZIP test fixture.
- Django tests, Vite production build, Docker image build, PostgreSQL/SMTP integration and real-browser E2E have not been executed in this authoring environment.

## Remaining gaps before v1.0.0

### Release blockers / high priority

1. Generate a real `frontend/package-lock.json` using registry access and switch CI/deployment to `npm ci`. Do not synthesize package integrity hashes.
2. Add malware scanning/quarantine for user uploads. Current format checks mitigate malformed files and archive expansion abuse; they are not antivirus and do not make untrusted content safe.
3. Execute the complete Windows release-check once the v1.0.0 feature set is frozen; include the full Django suite, React build, migration checks, static collection and maintenance dry-runs.
4. Run PostgreSQL migrations and full workflow tests against a real PostgreSQL instance, not only SQLite test databases.
5. Test real SMTP delivery for password reset and notification workflows without exposing reset tokens or credentials.
6. Validate TLS reverse-proxy headers, CSRF trusted origins, secure session/CSRF cookies and HSTS on the actual production domain.
7. Build and run the Docker Compose stack, verify health checks, persistent uploads and non-root runtime.
8. Rehearse encrypted database/media backup and restore, including rollback to a matching source/database version.

### Product / quality improvements

- Add server-side pagination/search to remaining admin collections where the current payload can still grow large (for example groups, subjects and teaching assignments).
- Add automated browser E2E tests for the student → teacher → grading flow and each role's access boundaries.
- Run responsive visual checks at mobile, tablet and desktop widths; add automated accessibility checks for forms, labels, contrast and keyboard navigation.
- Add operational monitoring/alerting for 5xx rates, slow requests, database health, email failures and storage growth.
- Consider a background task queue for large PDF/CSV reports and bulk notification fan-out if real deployment load justifies it.
- Define institutional data retention and deletion policy for student work, attendance and account records; audit-log retention alone does not cover all personal data.

## Planned work sequence

1. **v0.9.6 — dependency integrity and deployment reproducibility:** verified npm lockfile, CI `npm ci`, Python hash-lock where platform wheels allow it, build provenance and container scanning.
2. **v0.9.7 — upload quarantine:** scanner adapter, quarantine state, retry/failure handling and admin visibility; fail closed for public uploads until a scan completes.
3. **v0.9.8 — platform operations:** database/media backup automation, restore scripts, structured logs/metrics and operational alerts.
4. **v0.9.9 — product completeness:** remaining admin pagination/search, accessibility/mobile polish, audit/data-retention controls and browser E2E coverage.
5. **v1.0.0 release preflight:** freeze feature scope, run all Windows tests and production integrations, verify online deployment and prepare final project presentation/documentation.

## Release decision

**v0.9.5 is a development build, not a production release.** Static and standalone utility checks are positive, but runtime and deployment verification is intentionally deferred until the v1.0.0 feature set is complete. No production-readiness claim should be made before all release blockers above are closed and the final pre-release test run passes.
