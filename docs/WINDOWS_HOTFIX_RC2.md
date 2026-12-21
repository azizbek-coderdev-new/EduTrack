# Windows hotfix — v0.8.0-rc2

The v0.8.0-rc1 release-check script assumed `python.exe` was available on PATH. On some Windows installations, `python` resolves to the Microsoft Store App Execution Alias while `py` works normally.

The updated scripts select the interpreter in this order:

1. `.venv\Scripts\python.exe` if the project virtual environment exists.
2. `py -3` (Windows Python Launcher).
3. `python` as a final fallback.

A native Windows runner is included at `scripts\release-check.cmd`. Run it from PowerShell or Command Prompt with:

```powershell
cmd /c scripts\release-check.cmd
```

This uses Windows Command Prompt and does not require changing PowerShell ExecutionPolicy. If an organization-managed device blocks batch scripts too, ask its administrator to approve the project validation process rather than changing the policy yourself.

Python 3.14 is supported by Django 5.2 starting with Django 5.2.8; this project pins Django 5.2.20. See the official Django compatibility table: https://docs.djangoproject.com/en/6.0/faq/install/
