# EduTrack v0.9.3 QA status

## Confirmed baseline

The user confirmed v0.9.2 on Windows with 93/93 Django tests passing, React/Vite production build passing, Django static collection passing, migrations applied, and `release-check.cmd` reporting PASS.

## v0.9.3 source checks in authoring environment

- Python bytecode compilation and AST syntax checks: completed.
- React JSX parser check: completed with the installed TypeScript parser.
- JavaScript, JSON and YAML syntax checks: completed.
- Source route/component linkage and migration dependency checks: reviewed.
- Django runtime tests and Vite production build: not run here because Django and npm packages are not installed and package registries cannot be reached.

## New tests

- Audit write capture without request-body storage.
- Admin-only audit feed.
- Audit pagination and search.
- Invalid pagination rejected.
- Request ID present on reads while read-only requests are not audited.
- Student assignment listing uses bounded query count.
- Admin group counts use one annotated query.

Expected Django test count: 100. Re-run `cmd /c scripts\release-check.cmd` on the Windows target. Do not describe v0.9.3 as runtime-verified until that command passes.
