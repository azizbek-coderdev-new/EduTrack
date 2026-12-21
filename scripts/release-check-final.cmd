@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
if errorlevel 1 goto :root_failed

call scripts\release-check.cmd
if errorlevel 1 goto :base_failed

echo [FINAL 1/4] Strict dependency lockfile policy
if exist ".venv\Scripts\python.exe" goto :venv_python
where py >nul 2>nul
if errorlevel 1 goto :missing_python
py -3 scripts\check_dependency_policy.py --strict
if errorlevel 1 goto :dependency_policy_failed
py -3 -m pip install -r requirements-audit-tools.txt
if errorlevel 1 goto :python_audit_failed
py -3 -m pip_audit -r requirements.lock.txt -r requirements-audit-tools.txt -r requirements-lock-tools.txt
if errorlevel 1 goto :python_audit_failed
goto :frontend_audit

:venv_python
.venv\Scripts\python.exe scripts\check_dependency_policy.py --strict
if errorlevel 1 goto :dependency_policy_failed
.venv\Scripts\python.exe -m pip install -r requirements-audit-tools.txt
if errorlevel 1 goto :python_audit_failed
.venv\Scripts\python.exe -m pip_audit -r requirements.lock.txt -r requirements-audit-tools.txt -r requirements-lock-tools.txt
if errorlevel 1 goto :python_audit_failed

:frontend_audit
echo [FINAL 2/4] npm audit
pushd frontend
if errorlevel 1 goto :frontend_failed
if not exist package-lock.json goto :missing_npm_lock
call npm ci --no-audit --no-fund
if errorlevel 1 goto :npm_ci_failed
call npm audit --audit-level=high
set "NPM_EXIT=%ERRORLEVEL%"
popd
if not "%NPM_EXIT%"=="0" goto :npm_audit_failed

echo [FINAL 3/4] Confirm generated hash-lock files exist
if not exist "requirements-hashed.lock.txt" goto :missing_python_lock
if not exist "frontend\package-lock.json" goto :missing_npm_lock_root

echo [FINAL 4/4] EduTrack final release checks: PASS
exit /b 0

:root_failed
echo ERROR: Could not enter project root.
exit /b 1
:base_failed
echo ERROR: Base release checks failed.
exit /b 1
:missing_python
echo ERROR: Python Launcher was not found.
exit /b 1
:dependency_policy_failed
echo ERROR: Strict dependency policy failed. Generate and commit both lockfiles.
exit /b 1
:python_audit_failed
echo ERROR: Python dependency audit reported a vulnerability or could not complete.
exit /b 1
:frontend_failed
echo ERROR: Frontend folder was not found.
exit /b 1
:missing_npm_lock
popd
echo ERROR: frontend\package-lock.json is missing. Run scripts\bootstrap-lockfiles.cmd first.
exit /b 1
:npm_ci_failed
popd
echo ERROR: npm ci failed.
exit /b 1
:npm_audit_failed
echo ERROR: npm audit reported a vulnerability or could not complete.
exit /b 1
:missing_python_lock
echo ERROR: requirements-hashed.lock.txt is missing. Run scripts\bootstrap-lockfiles.cmd first.
exit /b 1
:missing_npm_lock_root
echo ERROR: frontend\package-lock.json is missing.
exit /b 1
