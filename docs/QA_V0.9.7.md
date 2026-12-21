# EduTrack v0.9.7 QA report

## Completed checks in the authoring environment

- Python AST parse: 83 source files passed.
- JSON parse: all repository JSON files passed.
- Dependency-policy helper tests: 10/10 passed.
- Python exact pin policy: passed.
- npm direct exact pin policy: passed.
- Dependency policy command: PASS WITH WARNINGS because genuine `frontend/package-lock.json` and `requirements-hashed.lock.txt` are not present.
- `node --check frontend/vite.config.js`: passed.
- React `App.jsx` parsed/transpiled with the globally available TypeScript JSX parser.
- `docker-compose.yml`, GitHub Actions CI workflow and Dependabot YAML parsed successfully.
- Isolated ClamAV protocol harness: 5/5 passed (clean response/framing, infected response, unavailable scanner, oversized stream, and concurrent attachment replacement).
- Source inventory: 139 Django test methods. This is a source count, not a claim that the Django suite ran.

## Not completed in this environment

- Django `check`, migration drift check and 139 Django tests: not run because Django is not installed in the authoring runtime.
- React Vite production build: not run; `vite` is not installed in the authoring runtime.
- Docker Compose validation/build, real ClamAV container integration and signature-database readiness: not run; Docker is unavailable here.
- PostgreSQL, SMTP, HTTPS reverse proxy, backup/restore and browser E2E: not run.
- Target Windows runtime QA is intentionally deferred until the v1.0.0 feature set is complete, per user instruction.

## Release note

Do not treat this report as a production-readiness certificate. Complete `docs/FINAL_RELEASE_GATE.md` before v1.0.0 approval.
