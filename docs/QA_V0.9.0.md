# EduTrack v0.9.0 — authoring QA report

**Status:** production-hardening build; not a production release.

## Verified during this update

- Production configuration helper accepts the synthetic CI configuration.
- 15 invalid/misconfigured production scenarios are rejected by the helper.
- 57 Python files parse successfully.
- 68 Django test methods are present in the source tree (56 RC5 baseline + 12 new production-configuration tests).
- Vite configuration passes Node syntax checking.
- `frontend/package.json` parses and matches root `VERSION` (`0.9.0`).
- Docker Compose and GitHub Actions YAML parse successfully.
- `.env*` files are excluded from the Docker build context.
- Dockerfile runs the application as the non-root `edutrack` user.

## Not verified in this authoring environment

- Full Django 68-test runtime suite.
- `manage.py check --deploy` using Django's runtime.
- `npm run build` for this version. No frontend dependency versions changed; the previous RC5 build was verified by the user.
- Docker image build, Compose startup and live PostgreSQL connection.
- Actual SMTP delivery, HTTPS reverse-proxy behavior, backup and restore.

The authoring environment has no Django installation, Docker CLI or project `node_modules`. Attempts to create a frontend lockfile could not reach the npm registry (`EAI_AGAIN`), so no fabricated lockfile was added. Direct frontend dependencies remain pinned to exact versions.

## Required next verification on the user's Windows machine

1. Apply the v0.9.0 patch without replacing `.env`, `db.sqlite3` or `media/`.
2. Run `py -3 manage.py check`.
3. Run `py -3 manage.py makemigrations --check --dry-run`.
4. Run `cmd /c scripts\release-check.cmd` and confirm 68/68 tests plus the Vite build.
5. Validate production config only with real PostgreSQL/SMTP/domain settings, then run Docker Compose behind HTTPS.
