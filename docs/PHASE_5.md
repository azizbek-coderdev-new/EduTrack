# EduTrack v0.5 — Attendance, notifications, user management and exports

## Delivered

- Added `AttendanceRecord` with status, note, date, teacher marker, a uniqueness constraint per student/lesson/date and a date/status index.
- Added `UserNotification` with recipient-scoped records, kind, actor, link, read timestamp and indexed unread lookups.
- Added teacher/admin attendance marking, teacher ownership checks, active group-member validation, future-date rejection, bulk atomic save and student-only personal history.
- Added automatic in-app notifications for new assignments, grades, announcements and absent/late attendance records.
- Added notification list, single-read and read-all endpoints. A user cannot read or mutate another user's notifications.
- Added admin user edit and active/inactive toggle endpoints. Self-deactivation/demotion and disabling the only active administrator are blocked; superuser accounts are protected from this endpoint.
- Added role-scoped CSV exports for grades and attendance; user export is admin-only. Exports include UTF-8 BOM for spreadsheet compatibility.
- Added React pages for Attendance, Notifications and Reports, plus user edit/activate/deactivate actions.
- Updated project README, architecture documentation and frontend package version to 0.5.0.

## Added endpoints

- `GET, POST /api/v1/attendance/`
- `GET /api/v1/notifications/`
- `POST /api/v1/notifications/<id>/read/`
- `POST /api/v1/notifications/read-all/`
- `GET /api/v1/reports/export/?kind=grades|attendance|users`
- `PATCH, PUT /api/v1/admin/users/<id>/update/`

## Tests added

- Teacher can mark attendance for their own group.
- Teacher cannot mark another teacher's group.
- Student can read their own attendance and cannot mark it.
- Admin can update an account; unsafe admin deactivation is rejected.
- Notification read access is recipient-scoped.
- CSV reports are returned and admin-only user exports are forbidden to students.

## Validation performed in this environment

- Python `compileall`: passed.
- TypeScript parser JSX/JS parse checks: passed.
- React JSX transpile parse: passed.
- Django test suite: not executed because Django is not installed and PyPI DNS/network access failed.
- Vite production build: not executed because npm dependencies are not installed and npm registry DNS/network access failed.

Run on a machine with package access:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
cd frontend && npm install && npm run build
```

The code is prepared for these checks, but no runtime test or successful production build is claimed yet.
