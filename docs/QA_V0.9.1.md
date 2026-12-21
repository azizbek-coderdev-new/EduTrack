# EduTrack v0.9.1 — authoring QA report

## Completed in this authoring environment

- Python source compilation passed for all 59 Python files.
- `config.production.production_configuration_errors` passed a valid sample and rejected missing database host, mismatched CSRF/ALLOWED_HOSTS origin, and credentials embedded in frontend URL.
- JavaScript syntax checks passed for `frontend/src/api.js` and `frontend/vite.config.js`.
- `frontend/package.json` parses and matches root `VERSION` (0.9.1).
- Docker Compose and GitHub Actions YAML parse successfully.
- Migration file imports and structural references parse; the migration is designed to fail clearly if duplicate non-empty emails already exist.
- No `.env`, database, user upload or generated build artifact is included in the release archive.

## Not run here

Django is not installed in this isolated authoring container and PyPI name resolution timed out, so the 82-test Django suite, `manage.py check`, migration execution, Vite production build, Docker build and PostgreSQL integration were not run here. The previous v0.8.0 RC5 baseline was confirmed by the user at 56/56 tests, and v0.9.0's 68-test suite was not reported as executed by the user.

The user must run the v0.9.1 release-check on Windows after patching. Expected result: 82/82 Django tests, Vite build and static collection all PASS.

## Dependency reproducibility

Python dependencies are pinned in `requirements.lock.txt` using the exact versions reported by the user's successful Windows install. A complete npm lockfile could not be regenerated because npm registry DNS requests timed out; direct frontend dependencies remain exact-pinned in `frontend/package.json`, and Docker/CI still use `npm install`. Generate and commit `frontend/package-lock.json` in an environment with npm registry access before calling the frontend dependency graph fully locked.
