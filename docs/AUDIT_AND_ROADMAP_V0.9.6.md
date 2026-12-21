# EduTrack audit and roadmap — v0.9.6

## Scope

This phase focuses on software supply-chain integrity and reproducible builds without changing application business logic or database schema.

## Findings and changes

| Priority | Finding | Change |
|---|---|---|
| High | Exact direct pins alone do not lock npm transitive dependencies. | Added lockfile bootstrap that creates a genuine package-lock and verifies it with `npm ci`; no integrity data was fabricated. |
| High | Python version pins did not verify downloaded artifact hashes. | Added `requirements.in`, pinned pip-tools, and a workflow to generate/verify a SHA-256 requirements lock with `--require-hashes`. |
| High | CI did not check known vulnerabilities in the Python/frontend dependency graph. | Added `pip-audit` and `npm audit --audit-level=high` to CI. |
| Medium | Dependency updates could be missed. | Added weekly Dependabot monitoring for pip, npm, Docker and GitHub Actions. |
| Medium | Docker build used install resolution rather than clean lock-driven installs. | Docker prefers `npm ci` and `pip install --require-hashes` when reviewed lockfiles exist; a version-pinned fallback emits warnings until then. |
| Medium | Dependency manifests could drift from exact direct pins. | Added offline dependency policy checker and helper unit tests. |
| Medium | Release automation did not distinguish development checks from the strict final gate. | Added `release-check-final.cmd`, requiring both genuine lockfiles and online vulnerability audits. |

## Verification performed in authoring environment

- Dependency policy helper test suite: 9/9 passed.
- Python direct dependency manifests: exact pins verified.
- npm direct dependency versions: exact semantic versions verified.
- `node --check frontend/vite.config.js`: passed.
- `bash -n` on shell maintenance scripts: required final verification.
- CI, Docker and Dependabot YAML: syntax parsed where a local YAML parser is available.
- ZIP CRC and file exclusion checks: required final verification.

## Known limitation

The authoring environment cannot resolve `registry.npmjs.org` (`EAI_AGAIN`) and cannot resolve PyPI. The actual package lock and Python hash lock were therefore not generated. The project includes a network-connected bootstrap script; it does not invent package integrity hashes. Until both generated files are committed, CI/Docker use exact-version manifest fallback with warnings. That fallback is pinned but not fully transitive/hash reproducible.

## User test policy

The user explicitly deferred Windows runtime tests until the v1.0.0 feature set is complete. This phase does not claim that Django tests, npm build, Docker build or production integrations were executed. The last user-confirmed full runtime gate remains v0.9.2 (93/93 Django tests); later feature versions require a complete final run before release.

## v1.0 gate

The final gate must generate and commit `frontend/package-lock.json` and `requirements-hashed.lock.txt`, run `scripts/check_dependency_policy.py --strict`, `npm ci`, `npm audit --audit-level=high`, pip hash-locked installation, `pip-audit`, the full Windows release-check, Docker/PostgreSQL/SMTP/HTTPS integration and browser E2E.
