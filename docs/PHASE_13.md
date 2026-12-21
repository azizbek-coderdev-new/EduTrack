# EduTrack Phase 13 — Audit trail and API efficiency

## Delivered

- Added request correlation UUIDs in the `X-Request-ID` response header.
- Added audit metadata for API writes only: actor, HTTP method, path, response status, request ID and timestamp. No body, query, password, token, cookie or IP address is stored. Auth endpoints are excluded.
- Added admin-only paginated/searchable audit feed and React activity-history page.
- Added indexes for chronological, actor and status-based audit queries.
- Removed student assignment submission N+1 query using `Prefetch(..., to_attr=...)`.
- Replaced group-level count queries with annotated aggregate counts.
- Added seven test methods for auditing, access control, pagination and query-count bounds.

## Database

Apply migration `api.0001_initial` after backing up the database.

## Notes

Audit storage is best-effort: database write failure is logged and does not fail the business request. Operators should monitor those server logs and set an institutional retention policy for audit data.
