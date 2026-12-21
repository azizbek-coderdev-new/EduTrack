# Performance notes — v0.9.5

- Student assignment lists use filtered prefetching; admin group counts use annotations.
- Paginated API lists cap `page_size` and maintain deterministic ordering.
- Notification and student attendance histories now support pagination.
- Student grade average and admin grade distribution use database aggregates instead of loading every score row into Python.
- Admin monthly trend counts use grouped `TruncMonth` queries instead of one query per month/metric. `User.date_joined` and `(Submission.status, Submission.submitted_at)` have supporting indexes.
- Search filters are bounded to 100 characters; query indexes are defined for high-value joins and date/status fields.

For production, inspect PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` against representative data before adding further indexes. Each index increases write/storage cost, so avoid speculative indexes without measured evidence.
