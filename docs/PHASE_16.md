# Phase 16 — v0.9.6 dependency integrity and reproducible builds

## Delivered

- Exact-version policy checker for Python and npm manifests.
- Lockfile bootstrap scripts for Windows CMD and Linux/macOS shell.
- Python hash-lock input manifest (`requirements.in`).
- `.npmrc` project settings.
- CI Python and frontend vulnerability audits.
- Weekly Dependabot configuration for pip, npm, Docker and GitHub Actions.
- Docker builds prefer clean npm installs and hash-verified Python installs when lockfiles are present.
- Regression tests for the dependency policy helper.

## Intentionally not fabricated

The authoring environment cannot resolve npm/PyPI package registries. No artificial `package-lock.json` or SHA-256 hashes were created. A real lockfile must be generated and reviewed on a network-connected machine.

## Release impact

This phase does not alter Django database models or add migrations. The v0.9.6 release-check can run offline and reports warnings until the generated lockfiles are committed. v1.0 release approval must use strict dependency policy mode.
