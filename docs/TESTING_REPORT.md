# EduTrack v0.8.0 RC5 — Testing report

**Date:** 2026-12-16
**Status:** Release candidate; targeted Windows rerun required.

## User-provided runtime evidence

The user has confirmed on Windows: Python 3.14.8, Django 5.2.20, migration application, `manage.py check`, migration drift check, original 47 Django tests (47/47 pass), Vite 8.4.2 production build, `collectstatic` (132 files), Django development server startup, all three role logins, and the assignment → submission → grading → student grade workflow.

## RC3 regression-suite result

The user's first 56-test run on RC3 reported 53 passing, 2 failures and 1 error. Review of the RC3 source shows those failures were test-suite defects, not confirmed application authorization defects:

1. The `other_teaching` fixture pointed to the same teacher as the primary group, so the teacher was assigned to the target group. An HTTP 201 response was therefore correct. RC4/RC5 now create a distinct second teacher and assert that the target group is not assigned to the teacher under test.
2. The file download test attempted to access `.content` on Django `FileResponse`, which is a streaming response. This raised `AttributeError` and left a file open during Windows temporary-directory cleanup. RC4/RC5 now consume `streaming_content` and close the response in `finally`.

RC5 further uses independent Django test clients for each role/session and checks the authenticated role through `/api/v1/auth/me/`, reducing session-switch ambiguity in authorization tests. Production authorization checks remain unchanged.

## Required next check on Windows

From the project root, after applying the RC5 patch:

```powershell
cmd /c scripts\release-check.cmd
```

Expected gates: `manage.py check`, migration drift, all 56 Django tests, Vite production build, and `collectstatic`. Do not consider RC5 test suite green until the user provides a successful result.

## Remaining release work

- [ ] RC5 Windows release-check reports all 56 tests passing.
- [ ] Docker image/Compose production validation.
- [ ] Verify attendance, material upload/download, announcements, PDF/CSV, schedule, responsive UI in browser.
- [ ] HTTPS deployment smoke test, email password reset, backups/restore.


## v0.9.0 production-hardening tests

Twelve new unit tests cover production configuration validation (strong secrets, PostgreSQL, hostnames, HTTPS, SMTP placeholders, secure cookies, HSTS and reverse-proxy headers). The helper was exercised directly with valid and invalid configurations during authoring. The full Django suite for v0.9.0 was not run in the artifact-authoring environment because Django is not installed there. The previous RC5 user-run result was 56/56 tests passed. Run `cmd /c scripts\release-check.cmd` from the project root after installing the new version to verify all 68 tests and the frontend build.
