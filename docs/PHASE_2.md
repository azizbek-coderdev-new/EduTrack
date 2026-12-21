# EduTrack — Phase 2: Database, Roles & Protected Files

## Delivered

- Added tracked initial migrations for `accounts`, `academics`, and `assignments`.
- Hardened model validation so only students can join groups and only teachers can own teaching assignments.
- Added schedule overlap validation for both the group and the teacher.
- Added private download views for course materials, assignment attachments, and student submissions.
- Removed the development-only public media route. Uploaded files must be delivered through authorized views.
- Restricted teacher announcements to groups they teach and made the target group mandatory for teachers.
- Added tests for registration role escalation, role access, group boundaries, cross-teacher grading, private downloads, and schedule conflicts.
- Improved demo data with a graded sample submission.

## Verification status

- Python source compilation: passed (`compileall` / `py_compile`).
- Django system checks and test suite: not executed in this container because Django is not installed and package installation cannot reach the package index.
- Run these commands locally after installing `requirements.txt`:

```bash
python manage.py migrate
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

## Next phase

- Run the initial migrations and execute the full test suite in a Django-enabled environment.
- Replace the built-in admin-only group management flow with a more polished in-app administration experience if required.
- Add pagination, search, and filtering for large user and submission lists.
- Add notifications and attendance after the MVP workflow is verified.
