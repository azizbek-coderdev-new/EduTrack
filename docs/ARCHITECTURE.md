# EduTrack React + Django architecture

## Request flow

1. React SPA renders Student, Teacher and Admin views.
2. Vite proxies `/api/*` requests to Django during development.
3. Django session authentication identifies the current user.
4. Django checks role and object ownership before returning or mutating data.
5. Django returns JSON; React updates the screen.
6. PostgreSQL is the production database; SQLite is used for the quickest local setup.
7. In production, the React build is copied to `static/react-build/`, collected by WhiteNoise and served by Django behind a TLS reverse proxy.

## Authentication and CSRF

- `GET /api/v1/auth/csrf/` issues a CSRF cookie and returns a masked token for the React client.
- React sends `X-CSRFToken` with state-changing requests.
- Django session cookie remains HttpOnly.
- Development Vite origins are listed in `CSRF_TRUSTED_ORIGINS` only while `DEBUG=True`.
- The React application uses same-origin requests through Vite proxy; no permissive CORS policy is enabled.
- Password reset uses Django's time-limited token generator; the frontend link carries UID/token in the URL fragment so the token is not sent as a normal HTTP path/query to the server.

## Authorization rules

- Student: only assignments and materials connected to their group; only their own submission, grades and attendance.
- Teacher: only groups and assignments they teach; only submissions for their own teaching assignments; attendance marking is restricted to their teaching assignments.
- Admin: user, group, subject and teaching-assignment management; all attendance/grades and aggregate analytics.
- Notifications: every notification is scoped to its recipient; read actions cannot access another user's notifications.
- CSV/PDF reports: student exports are self-scoped, teacher exports are scoped to their teaching assignments, and user/overview exports are admin-only.
- Profile: a user can edit only their own profile. Role and account activity cannot be changed through the profile API.
- Password changes require the current password; reset tokens expire after the configured timeout (default one hour).
- Deactivated accounts are rejected by authenticated API endpoints and are signed out on the next API request.

## Frontend build and deployment

`frontend/vite.config.js` outputs the production SPA to `static/react-build/`. The Dockerfile builds it with Node, then copies the compiled assets into the Python runtime image. Compose starts PostgreSQL, waits for its healthcheck, runs migrations and `collectstatic`, then starts Gunicorn. Persistent Docker volumes hold PostgreSQL data and uploaded media.

Production deployment uses fail-fast configuration validation: non-placeholder secrets, PostgreSQL, explicit public `ALLOWED_HOSTS`, HTTPS `FRONTEND_BASE_URL`, SMTP, `SECURE_SSL_REDIRECT`, one-year HSTS and a TLS reverse proxy forwarding `X-Forwarded-Proto: https` are mandatory. See `docs/PRODUCTION_SECURITY.md`.

## API conventions

Successful response:

```json
{"ok": true, "data": {}}
```

Error response:

```json
{"ok": false, "message": "...", "errors": {}}
```

The academic data model includes `AttendanceRecord` (unique per teaching assignment, student and date) and `UserNotification` (recipient, actor, type, body, link and read timestamp). Admin analytics are calculated from the existing records and require no schema migration. PDF exports use ReportLab and enforce per-role query scopes before building the document.

The API intentionally uses Django's built-in `JsonResponse` and session/CSRF middleware for this MVP, so an extra REST framework package is not required yet. A later API expansion can introduce Django REST Framework serializers and routers without changing the React/backend separation.


## Operational readiness (v0.8 RC)

- `GET /api/v1/health/` performs a database readiness check and returns HTTP 503 when the database is unavailable; error details are kept in server logs.
- Docker Compose maps the web service to loopback by default and uses the health endpoint for container health status. Place a TLS reverse proxy in front of it for public access.
- GitHub Actions runs Django checks, migration drift checks, Django tests, React production build and Docker Compose configuration validation on pushes and pull requests.
- The API normalizes non-object JSON payloads to an empty object so malformed payload shapes return validation errors rather than server exceptions. Registration and administrator user creation validate model fields and reject duplicate email addresses.
- The React shell includes an error boundary, skip navigation, accessible menu labels/current-page state, live announcements and reduced-motion support.


## Release hardening (v0.8)

- Grade submission validation rejects non-finite decimals and respects the 10,000-point maximum with a compatible Decimal precision.
- Schedule validation rejects simultaneous use of a group, teacher, or physical room.
- PDF generation prefers DejaVu Sans on the production container for Latin/Cyrillic coverage.
- Docker Compose enables `SECURE_SSL_REDIRECT`; deploy only behind a TLS reverse proxy forwarding `X-Forwarded-Proto: https`. The internal health check supplies that header to avoid a false redirect failure.
- The release candidate is statically validated, but not runtime-certified until the full Django, Vite, Docker, and browser checks pass.


## Request tracing and audit

`RequestAuditMiddleware` adds a UUID `X-Request-ID` response header. Mutating `/api/v1/` requests are recorded in `api.AuditEvent` with actor, method, path, response code and timestamp. Request bodies and query parameters are not persisted. The read API is admin-only and page-based.

Student assignment listing uses a filtered prefetch for the signed-in student's submissions, while administrator group counts are computed in a single annotated aggregate query to avoid N+1 database round-trips.
