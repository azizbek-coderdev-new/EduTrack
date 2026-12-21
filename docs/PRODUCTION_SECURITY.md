# Production security controls

EduTrack v0.9.1 adds fail-fast production configuration validation.

The application refuses to load production settings when any of the following are unsafe or missing:

- `SECRET_KEY` is short or resembles a placeholder.
- `DEBUG=True`.
- `DB_ENGINE` is not PostgreSQL.
- `DB_PASSWORD` is weak or a placeholder.
- `ALLOWED_HOSTS` has no explicit public host or contains `*`.
- `FRONTEND_BASE_URL` is not HTTPS.
- Email delivery uses the console backend instead of SMTP.
- SMTP host/sender information is missing or credentials are incomplete/placeholders.
- TLS and SSL SMTP modes are enabled simultaneously.
- HTTPS redirect, one-year HSTS, forwarded-proto trust, secure session cookies or secure CSRF cookies are missing.
- A configured CSRF trusted origin is not HTTPS, points at a placeholder/local hostname, or is not present in the public `ALLOWED_HOSTS` set. Database name, user and host must also be non-empty; frontend URLs may not embed credentials. SMTP port must be valid.

Docker runs the app under a dedicated unprivileged user. Container health checks set the forwarded HTTPS scheme so Django's SSL redirect does not cause a false-negative readiness probe. The app port remains bound to loopback for use behind a TLS reverse proxy.

These checks reduce configuration mistakes; they do not replace infrastructure security review, secrets management, dependency updates, backup verification or external penetration testing.


## HSTS subdomains caution

The production template does not enable `SECURE_HSTS_INCLUDE_SUBDOMAINS` or preload by default. Enable those directives only after confirming every subdomain is HTTPS-only and its certificates/renewal are reliable. Django's deployment check may warn about `SECURE_HSTS_INCLUDE_SUBDOMAINS=False`; treat that warning as an infrastructure decision, not a reason to enable it blindly. See the [Django 5.2 SecurityMiddleware documentation](https://docs.djangoproject.com/en/5.2/ref/middleware/#http-strict-transport-security).


## Authentication throttling

API login requests are rate-limited using database-backed buckets. Bucket keys are HMAC digests; raw client IP addresses, usernames and email addresses are not stored. Defaults are 8 failed login attempts per identity/IP pair and 24 per source IP within 15 minutes. Public registrations are limited to 5 requests per identity/IP pair and 20 per source IP per hour. Password-reset requests are limited to 3 per identity/IP pair and 10 per source IP per hour.

Run `python manage.py cleanup_auth_rate_limits` daily to remove expired throttle metadata older than two days. Behind a reverse proxy, configure the proxy/server so Django's `REMOTE_ADDR` is the actual client address (only trust forwarding headers from known proxy addresses). Keep an edge rate limit on `/api/v1/auth/login/`, `/api/v1/auth/password-reset/`, and `/control-room/login/` as defense in depth.

Teacher-facing submission and attendance payloads expose only a student's display name and internal identifier, not personal email or phone details. Administrators can still access contact details through the dedicated user-management endpoint.

## User-upload malware controls (v0.9.7)

All learning materials, assignment attachments and student submissions are quarantined until the configured ClamAV service returns an explicit clean response. Pending, infected and error states are never downloadable. Keep ClamD on an isolated private network: its TCP protocol is not encrypted or authenticated, and the port must not be published publicly. Monitor signature freshness and retry pending/error records with `python manage.py scan_pending_uploads`. Antivirus scanning reduces known-malware risk but does not make untrusted uploaded content inherently safe.
