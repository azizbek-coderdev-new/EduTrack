# Phase 10 — Production hardening (v0.9.0)

## Delivered

1. **Fail-fast production configuration:** startup validation rejects placeholder/short secrets, SQLite, weak database passwords, wildcard/example hosts, HTTP frontend URLs, console email, placeholder SMTP configuration, incomplete SMTP authentication, conflicting SMTP TLS modes, missing HTTPS redirect/HSTS/reverse-proxy settings and insecure cookies.
2. **Dedicated production environment template:** `.env.production.example` is separate from the local development `.env.example`.
3. **Container least privilege:** Docker image creates and runs under the unprivileged `edutrack` user; media and static collection directories are prepared for that user.
4. **HTTPS-aware health checks:** Docker and Compose readiness probes pass `X-Forwarded-Proto: https` to avoid false failures when `SECURE_SSL_REDIRECT` is enforced behind TLS termination.
5. **Deployment preflight:** Compose runs `manage.py check --deploy` before migrations and startup.
6. **CI release gate:** CI now performs a production-configuration `check --deploy` using synthetic test settings; no real secrets are stored in CI.
7. **Operational runbook:** production start, first-admin creation, backup, restore verification, health verification and rollback are documented.
8. **Regression coverage:** twelve tests exercise valid and unsafe production environment configurations.

## Verification performed in authoring environment

- 57 Python source files parsed successfully.
- Production configuration helper passed a representative valid configuration.
- Production configuration helper rejected weak secrets, SQLite, wildcard/example hosts, HTTP frontend URL, console email, incomplete SMTP auth, placeholder SMTP credentials, insecure transport/HSTS and conflicting SMTP modes.
- `frontend/package.json` parsed and Vite configuration passed `node --check`.
- Docker Compose and GitHub Actions YAML parsed successfully.
- Version metadata synchronized to `0.9.0`.

## Not yet runtime-verified here

The artifact-authoring environment does not have Django or Docker installed and has no project `node_modules`. Therefore the full Django suite, `manage.py check --deploy`, Docker image build and production compose startup have not been run here. The user previously verified RC5 with 56/56 tests, React build and static collection. The v0.9.0 full suite contains 68 tests and must be run on the user's installed environment before considering this a production release.
