# Upgrade guide — RC5 to v0.9.0

This is an application source/configuration update. It does not add database migrations.

## Safe upgrade on Windows

1. Stop the Django and Vite terminals with `Ctrl+C`.
2. Keep a copy of your current project folder. Do not delete `.env`, `db.sqlite3`, or `media/`.
3. Extract the v0.9.0 patch ZIP into the existing project root and choose **Replace files**.
4. Open PowerShell in the project root and run:

```powershell
py -3 manage.py check
py -3 manage.py makemigrations --check --dry-run
cmd /c scripts\release-check.cmd
```

The v0.9.0 source contains 68 Django test methods. RC5's 56/56 test result is the previous baseline; the 12 added production configuration tests still require execution in the upgraded project.

## What changed

- Production settings now refuse placeholder secrets, SQLite, placeholder/public hostname errors, HTTP frontend URLs, console email and missing HTTPS/proxy settings.
- `.env.production.example` is for actual production deployment. Keep using `.env.example` for local development.
- Docker runs as a non-root user and its health checks understand forwarded HTTPS.
- Docker Compose checks production settings before applying migrations.

## Local development

The current local `.env` with `DEBUG=True`, SQLite and console email continues to work. No new Python or npm package is required for v0.9.0. The frontend package metadata was bumped to 0.9.0, but application dependencies did not change.

## Production migration

Do not point a production `.env` at the development template. Copy `.env.production.example`, replace every placeholder, configure a real TLS reverse proxy and SMTP relay, and follow `docs/PRODUCTION_RUNBOOK.md`. Production startup intentionally fails when required settings are incomplete.
