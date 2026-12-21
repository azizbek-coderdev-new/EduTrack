# EduTrack v1.0.0-rc1 — Windows test-feedback hotfix

**Date:** 2026-12-18
**Base:** EduTrack v1.0.0-rc1
**Hotfix scope:** test-fixture correctness and cross-platform release-check output.
**Production decision:** NO-GO until the complete post-hotfix suite and remaining release gates pass.

## Windows run received from the project owner

The submitted Windows run confirmed:
- Python dependency installation completed.
- `manage.py check` passed with no issues.
- `makemigrations --check --dry-run` reported `No changes detected`.
- Database migrations completed successfully.
- `migrate --check` returned to the prompt without an error.
- Django discovered 187 tests.
- Before this hotfix: 184 passed, 2 failed, 1 skipped.

## Failures corrected

1. `api.tests.UploadSignatureValidationTests.test_rejects_high_compression_ratio_zip_archive`
   - Root cause: the shared ZIP test fixture used Python's default `ZIP_STORED` method, so its 5 MiB repeated-text fixture had a compression ratio of 1 and did not exercise the high-compression-ratio guard.
   - Correction: test ZIP fixtures now use `ZIP_DEFLATED` at compression level 9. A direct validator check confirmed a 5 MiB fixture compressed to approximately 5 KiB (ratio > 1,000) is rejected by the configured upload validator.

2. `scripts.tests.test_release_artifact.ReleaseArtifactPolicyTests.test_source_accepts_consistent_rc_version_and_warns_for_missing_locks`
   - Root cause: the release checker used `str(Path.relative_to(...))`, which emits backslashes on Windows while the test and release output contract expect stable POSIX paths.
   - Correction: use `.as_posix()` for missing lockfile paths.

## Checks executed for this hotfix in the authoring environment

- Release artifact helper tests: 10/10 passed after the path correction.
- Direct upload-validator check: a real DEFLATED high-ratio archive was rejected.
- Full Django test suite was not re-run here because Django is not installed in the authoring runtime.
- The project owner must run the two targeted Windows tests below, then the full suite.

## Windows verification commands

```powershell
.\.venv\Scripts\python.exe manage.py test api.tests.UploadSignatureValidationTests.test_rejects_high_compression_ratio_zip_archive --verbosity 2
.\.venv\Scripts\python.exe manage.py test scripts.tests.test_release_artifact.ReleaseArtifactPolicyTests.test_source_accepts_consistent_rc_version_and_warns_for_missing_locks --verbosity 2
.\.venv\Scripts\python.exe manage.py test --verbosity 2
```

Expected full-suite result after the hotfix: no failures. One platform-specific POSIX executable-mode test may remain skipped on Windows.

## Directory/version identity check

The submitted PowerShell prompt shows a directory named `edutrack-v0.8.0-rc1\\edutrack-v0.8.0`, although the test output contains v1.0 RC1 release-checker tests and v0.9.7+ migrations. Folder names can be stale after extraction, so verify the actual source metadata:

```powershell
Get-Content .\\VERSION
(Get-Content .\\frontend\\package.json -Raw | ConvertFrom-Json).version
```

Both must report `1.0.0-rc1` before applying this hotfix.

## Important remaining release gates

The submitted run did not cover the Vite production build, `npm audit`, genuine npm/Python hash-lock generation, PostgreSQL, SMTP, ClamAV service connectivity, Docker, live Playwright browser workflows, backup restore rehearsal, or production HTTPS configuration. This hotfix does not close those gates.

**Decision remains NO-GO for production.**
