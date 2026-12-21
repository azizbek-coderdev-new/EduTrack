# EduTrack v0.6 — Analytics, PDF reporting, profile and password recovery

## Delivered

- Added an administrator-only analytics endpoint with active user counts, six-month attendance/submission/user trends, attendance status distribution, graded-score bands, average percentage and largest groups by enrollment.
- Added the React Analytics page for administrators with responsive stat cards, lightweight CSS/SVG-style bar visualizations, status breakdown and monthly table.
- Added a private profile API (`GET/PATCH /api/v1/profile/`) that only allows the signed-in user to edit their own first name, last name, email and phone. Email duplication is rejected.
- Added password change API requiring the current password, matching confirmation and Django password validation. The current session remains active after a successful change.
- Added time-limited password reset request/confirm endpoints using Django's `PasswordResetTokenGenerator`. The public request response does not confirm whether an email exists. Delivery errors are logged server-side without exposing account existence.
- Added configurable console/SMTP email settings and a frontend reset flow using a tokenized hash URL. Default token lifetime is one hour.
- Added role-scoped PDF reports for attendance and grades, plus an administrator-only overview PDF. Reports are paginated, include a repeated table header and are marked private/no-store.
- Added the React Profile page, profile navigation for all roles, password update forms, forgot-password screen and reset-token screen.
- Added a multi-stage Dockerfile (Node React build + Python Django runtime), Compose PostgreSQL/web services, environment-based database credentials and persistent media storage.
- Added production configuration guard that rejects a placeholder development secret when `DEBUG=False`.
- Updated README, API endpoint reference, architecture notes and frontend package version to 0.6.0.

## Added endpoints

- `GET, PATCH /api/v1/profile/`
- `POST /api/v1/profile/password/`
- `POST /api/v1/auth/password-reset/`
- `POST /api/v1/auth/password-reset/confirm/`
- `GET /api/v1/analytics/` (admin only)
- `GET /api/v1/reports/pdf/?kind=attendance|grades`
- `GET /api/v1/reports/pdf/?kind=overview` (admin only)

## Tests added

- Profile editing persists allowed profile fields.
- Password change checks the current password and preserves the current session.
- Password reset sends a one-hour token link and accepts a valid token.
- Unknown email reset requests return the same generic message and do not send mail.
- Analytics is denied to non-administrators and returns the expected six-month data shape to administrators.
- Attendance and grade PDFs are returned with the PDF content type and student-scoped access; overview PDF is admin-only.

## Validation performed in this environment

- Python `compileall` / `py_compile`: passed.
- TypeScript parser checks for React JSX, JavaScript API client and Vite config: passed.
- ReportLab helper smoke test: generated a sample table PDF and rendered it to PNG; page layout was visually inspected.
- Django tests and `manage.py check`: not run because Django is not installed and PyPI DNS access failed during `pip install`.
- Vite production build: not run because npm dependencies are not installed and npm registry access is unavailable.
- Docker image build: not run because external image/package registries are inaccessible in this environment.

Run on a machine with package and Docker registry access:

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
cd frontend && npm install && npm run build
cd .. && docker compose config
```

The source and deployment files are prepared, but no successful runtime test, Vite build or Docker build is claimed yet.
