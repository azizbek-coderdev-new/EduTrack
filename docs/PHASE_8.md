# EduTrack v0.8.0 — Release audit and hardening

## Scope

This phase audits the v0.7.0 source, fixes confirmed defects, improves release reproducibility, and documents which checks could and could not be executed in the current environment.

## Confirmed defects fixed

1. **Non-finite grade values:** `Decimal('NaN')` could be parsed successfully and later raise during numeric comparison. The grade endpoint now rejects all non-finite decimals before range checks.
2. **Maximum score precision:** the API permitted a maximum score of 10,000, while a six-digit Decimal field could not store `10000.00`. The submission score field now uses seven digits and a migration updates the schema; assignment maximum scores are validated up to 10,000.
3. **Schedule room collisions:** overlapping lessons were checked for group and teacher conflicts but not for a shared physical room. Room conflicts are now checked case-insensitively as well.
4. **Malformed JSON shapes:** JSON arrays/scalars are normalized to an empty object, so object-only API endpoints return validation errors rather than attribute errors.
5. **Overlong and malformed input:** additional API tests cover overlong announcement titles and invalid subject color values; the models are validated before persistence.
6. **PDF font fallback:** the app now checks DejaVu Sans, Liberation Sans, and Windows Arial before falling back to ReportLab Vera. The production Docker image installs DejaVu fonts so Latin and Cyrillic text have glyph coverage in the standard container image.
7. **Production HTTPS configuration:** Docker Compose no longer hardcodes `SECURE_SSL_REDIRECT=False`; operators can set it in `.env` after HTTPS termination is configured.
8. **Build context hygiene:** `.dockerignore` excludes local environments, generated assets, uploaded media, caches, and logs. CI now includes a production container image build job.
9. **Role/data consistency:** administrators can no longer change the role of an account that already has academic history, preventing an existing student/teacher record from being reinterpreted under a different role.

## Additional hardening retained from previous phases

- CSV exports use private/no-store cache headers and mitigate spreadsheet formula injection.
- Uploaded files are served through authorization-checked download views rather than a public media route.
- Demo seed accounts are refused when `DEBUG=False`.
- Password reset responses do not reveal whether an email exists.
- Role checks and per-user/per-teacher data scoping are enforced by the API.
- Default production `DEBUG` is false and production requires a non-placeholder secret key.

## Added regression coverage

The source suite originally contained **47 Django test methods**. The user ran those 47 tests on Windows and reported `Ran 47 tests ... OK`. RC3 adds **9 more regression tests**, bringing the source total to **56**; the 9 added tests have not yet been run in the user environment. New v0.8 regression tests cover:

- JSON array payload validation;
- announcement title length validation;
- subject color format validation;
- `NaN` grade rejection;
- storing the maximum `10000.00` score;
- rejecting grades with more than two decimal places;
- private cache headers on CSV export;
- room/time schedule collisions;
- role changes blocked for users with linked academic records.

The original 47 tests passed in the user-provided Windows run. The first combined 56-test RC3 run reported 53 pass, 2 fail and 1 error; RC4 fixes the test fixture and stream-reading assertion.

## Release status

**Status: Release Candidate (RC), partially runtime-verified on the user’s Windows machine.** The user reported successful `manage.py check`, `makemigrations --check --dry-run`, all 47 original Django tests, Vite production build, migrations, demo seed, `collectstatic`, Django development server, login for all three roles, and the core assignment → submission → grading → student grade workflow. RC3 adds 9 backend regression tests and a Material `.zip` validator migration. The first 56-test run exposed test harness issues, corrected in RC4; a clean 56-test rerun is still required. PostgreSQL production mode, Docker image build, and full responsive-browser checks are not yet verified.

Run `scripts/release-check.ps1` on Windows or `scripts/release-check.sh` on Linux/macOS after installing the requirements. The GitHub Actions workflow also runs backend checks, frontend build, Compose validation, and a Docker image build on GitHub-hosted runners.
