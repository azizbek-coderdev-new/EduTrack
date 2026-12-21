# EduTrack Phase 14 — Audit retention and operational lifecycle

## Delivered

- Added a configurable audit metadata retention policy. Default: 180 days; permitted range: 30–3650 days.
- Added `prune_audit_events` management command.
- Added `--dry-run` to preview the number of events that would be removed.
- Added bounded batch deletion so a large audit table is not removed in one long transaction.
- Added tests for deletion boundaries, dry-run non-destructive behavior, configured default retention, invalid retention values and invalid batch sizes.
- Documented scheduling and operational backup considerations.

## Operations

Preview: `py -3 manage.py prune_audit_events --dry-run`

Execute: `py -3 manage.py prune_audit_events`

Override: `py -3 manage.py prune_audit_events --days 365 --batch-size 500`

Use Windows Task Scheduler or cron to run daily/weekly. Review the dry-run output before enabling scheduled deletion in a production environment.
