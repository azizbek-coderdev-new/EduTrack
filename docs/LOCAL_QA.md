# EduTrack v0.9.2 — Local QA instructions

Run all commands from the project root (the folder containing `manage.py`). Preserve `.env`, database and `media/` files when updating source.

## One-command Windows release check

First apply migrations, then run the release script:

```powershell
py -3 manage.py migrate
cmd /c scripts\release-check.cmd
```

The script checks Python dependencies, Django configuration, model/migration drift, unapplied migrations, the full Django test suite, Vite production build and static collection. For v0.9.2, the source inventory contains 93 Django test methods; release acceptance requires the test runner to report `Ran 93 tests` and `OK`, followed by `EduTrack release checks: PASS`.

## Manual browser checks still required

The Django test client validates backend API behavior but cannot fully validate visual layout or real browser interactions. After starting Django and Vite in separate terminals:

1. Open `http://127.0.0.1:5173/` while Django listens at `http://127.0.0.1:8000/`.
2. Verify Student, Teacher and Admin dashboards render without browser-console errors.
3. Verify the complete assignment → submission → grading → student feedback workflow.
4. Verify attendance, announcements, notifications, schedules, materials, PDF and CSV exports.
5. At a narrow viewport, test the menu, forms, tables, dialogs and keyboard focus order.
6. Verify unauthorized users cannot access another role's data or another group's files.

Do not use demo credentials on an internet-facing deployment. Remove demo accounts before public release.

## Production checks

Use a separate production environment and real secrets. Configure PostgreSQL, SMTP, exact allowed hosts and CSRF origins, HTTPS reverse proxy headers and secure cookies. Then run:

```powershell
py -3 manage.py check --deploy
```

Complete PostgreSQL backup/restore and actual email delivery checks. The local SQLite test run does not replace production PostgreSQL verification.


## v1.0.0-rc1 candidate checks

Run the release source artifact policy from the project root:

```powershell
py -3 scripts/check_release_artifact.py --source . --allow-runtime-data
```

The full acceptance sequence is in `docs/V1.0_RELEASE_PLAN.md`. The final gate requires authentic dependency lockfiles and a complete Windows release check; missing results are recorded as NOT RUN, never PASS.
