# EduTrack v0.9.6 QA report

## Verification performed in the authoring environment

- Python syntax compilation: 78 source files passed.
- Dependency-policy helper tests: 10/10 passed.
- Exact Python pins: `requirements.lock.txt`, `requirements.in`, `requirements-audit-tools.txt` and `requirements-lock-tools.txt` passed.
- Exact npm direct pins: `frontend/package.json` passed.
- Strict dependency policy correctly fails while the two genuine lockfiles are absent.
- Non-strict dependency policy passes with explicit warnings for the absent npm and Python hash lockfiles.
- JSON package manifest and YAML workflows/configuration parsed successfully.
- Shell maintenance scripts passed `bash -n`.
- `node --check frontend/vite.config.js` passed.

## Network limitation and lockfile status

A registry connectivity check failed with `EAI_AGAIN` for `registry.npmjs.org`. PyPI DNS is also unavailable from this environment. Consequently, no real `frontend/package-lock.json` or `requirements-hashed.lock.txt` was generated. This is intentional: package integrity hashes must come from the package registry and must not be invented. The Windows and shell bootstrap scripts are included for a connected development machine.

Until both lockfiles are reviewed and committed, the project uses exact-version dependency manifests with a warning fallback in CI and Docker. This is not full transitive/hash reproducibility.

## Runtime status

Per the user's explicit instruction, Windows runtime testing is deferred until the v1.0 feature set is complete. This phase does not claim execution of the 130 Django test methods, Vite production build, npm audit, pip-audit, Docker build, PostgreSQL/SMTP integration or browser E2E. GitHub Actions is configured to run the relevant tests and dependency audits when the repository is pushed to a network-enabled runner.

## Release requirement

Before v1.0, run `cmd /c scripts\bootstrap-lockfiles.cmd`, review and commit both lockfiles, then run `python scripts/check_dependency_policy.py --strict` and `cmd /c scripts\release-check-final.cmd`. The final gate requires clean `npm ci`, `npm audit`, pip hash installation, `pip-audit`, the complete Django suite and production integration checks.
