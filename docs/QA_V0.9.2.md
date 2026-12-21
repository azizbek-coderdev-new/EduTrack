# EduTrack v0.9.2 — authoring QA report

## Changes

- Added file signature/content validation for uploaded documents and images in API, model and form validation paths.
- Added eleven tests for mismatched signatures, DOCX/PPTX package structure, invalid ZIP archives, empty/binary text, oversized uploads and model-level validator coverage.
- Updated version metadata to 0.9.2 and corrected earlier test-count/documentation inconsistencies.

## Checks performed in the authoring environment

- All 62 Python files parse; the standard-library upload validator passed 15 standalone PDF, PNG, JPEG, ZIP, DOCX, PPTX, unsupported-extension, empty, malformed, binary and oversized sample scenarios.
- Node syntax checks pass for JavaScript configuration/API modules.
- JSON and YAML files parse.
- Production configuration validator passes a known-good sample and rejects unsafe samples.
- Version metadata matches in root VERSION and frontend/package.json. Both model-validator migration files parse and reference the shared validator.
- Release archive excludes secrets, local databases, media uploads and generated virtual environments.

## Not run in the authoring environment

- Django runtime tests and migrations (Django is not installed here).
- Vite production build (frontend dependencies are not installed here).
- Docker build and real PostgreSQL/SMTP integration.
- Real browser-based responsive/accessibility QA.

The source contains 93 Django test methods. The previous v0.8.0 RC5 Windows baseline of 56/56 tests and Vite build was confirmed by the user. The v0.9.2 93-test suite must be run with `cmd /c scripts\release-check.cmd` on the user's Windows machine before accepting this version.

## Dependency reproducibility

Python dependencies are version-pinned in `requirements.lock.txt` without hashes. Direct npm dependencies are pinned in `frontend/package.json`, but `frontend/package-lock.json` is not included; generate it in a network-enabled environment and switch CI/Docker installation to `npm ci` before describing the frontend dependency graph as fully locked.
