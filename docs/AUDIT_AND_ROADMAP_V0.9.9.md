# EduTrack v0.9.9 audit and roadmap

## Addressed

- Added update/archive/delete routes for core admin entities with role gates, validation and academic-history protection.
- Added server-side search and pagination to admin groups, subjects, teaching assignments and schedule lists.
- Added schedule edit-time conflict validation.
- Added a read-only retention inventory and institution policy template; no academic-record deletion automation was introduced.
- Improved admin table tools and accessible action labels; prepared Playwright staging browser smoke tests.

## Known constraints

- Form lookups use a bounded first page (up to 100 options); very large installations should add search-as-you-type remote select widgets in a later iteration.
- Subject/teaching-assignment deletion is intentionally blocked when referenced by learning history.
- E2E suite is opt-in and must run against disposable staging data.
- Django runtime tests, migration checks, Vite build and Windows/browser validation were not executed in the isolated authoring environment because runtime dependencies are absent.
- npm/Python transitive hash lockfiles still require a network-connected bootstrap and review.

## v1.0.0 release blockers

1. Generate/review real npm and pip hash lockfiles.
2. Run full Django test suite, migration drift checks and the regular/final release scripts on Windows and CI.
3. Run the new Playwright workflows and broader student/teacher/admin E2E on staging.
4. Verify PostgreSQL, SMTP, ClamAV, Docker and backup/restore integrations.
5. Approve institutional data retention policy, access boundaries, backup expiration and deletion workflows.
6. Complete mobile/responsive and accessibility review with assistive technology.

## Decision

v0.9.9 is a development build, not a production-approved release.
