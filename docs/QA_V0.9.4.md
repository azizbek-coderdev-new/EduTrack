# EduTrack v0.9.4 QA status

## Source-level checks

- Python syntax, Django model/command imports and test source inventory are checked in the authoring environment.
- The previous v0.9.2 user-verified runtime baseline passed 93/93 tests, Vite production build and static collection.
- The user-verified v0.9.2 result remains the last Windows runtime confirmation. v0.9.3/v0.9.4 additions require a new Windows release-check run.

## New tests

- Expired audit events are deleted while recent events are retained.
- Batch deletion works with small batches.
- Dry-run reports candidates without deleting data.
- Configured default retention is honored.
- Invalid retention period and batch-size values are rejected.

## Required target-environment validation

Run `py -3 manage.py check`, `py -3 manage.py makemigrations --check --dry-run`, `py -3 manage.py migrate --check`, and `cmd /c scripts\release-check.cmd`. Expected source test inventory: 105 methods; the 8-stage release check also runs a non-destructive audit-retention dry-run. Runtime execution is still required on Windows. Also verify the audit page still loads for admins and remains forbidden to teachers/students.
