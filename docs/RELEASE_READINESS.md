# EduTrack v1.0.0-rc1 — Release readiness

## Current decision

**Release candidate only; NOT approved for production.** v1.0.0-rc1 freezes feature scope and adds release artifact validation, Windows CI, a strict major-release dependency gate, role-focused Playwright smoke tests and release/rollback governance.

## Candidate checks available in this environment

- v0.9.9 base ZIP integrity independently verified.
- 21 existing standard-library helper tests passed before RC changes.
- Python 3.13.5 and Node 22.16.0 are available.
- Django and Vite dependencies are unavailable in this environment; registry access did not provide installable packages.
- The candidate therefore does not claim Django runtime, migrations, frontend production build, npm/pip vulnerability audit, Windows workstation or production integration passes.

## Mandatory before v1.0.0

- Generate and review `frontend/package-lock.json` and `requirements-hashed.lock.txt` from trusted registries; strict dependency policy must pass.
- Run full Django tests, migration checks, frontend build and `scripts/release-check-final.cmd` on Windows.
- Run student, teacher and admin Playwright/browser E2E in disposable staging.
- Verify PostgreSQL, SMTP, HTTPS proxy, ClamAV, Docker, monitoring, backup/restore and off-host encrypted backups.
- Complete accessibility and mobile review; obtain institutional data-retention approval.
- Attach evidence and signatures using `docs/RELEASE_SIGNOFF_TEMPLATE.md`.

See `docs/V1.0_RELEASE_PLAN.md` and `docs/FINAL_RELEASE_GATE.md`.
