@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
if errorlevel 1 goto :root_failed

where npm >nul 2>nul
if errorlevel 1 goto :missing_npm
if not exist "requirements.in" goto :missing_python_input
if not exist "frontend\package.json" goto :missing_package_json

rem Prefer the project virtual environment so tooling installs do not modify global Python.
set "PYTHON="
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
if not defined PYTHON (
    where py >nul 2>nul
    if errorlevel 1 goto :missing_python
    set "PYTHON=py -3"
)

echo Using Python interpreter: %PYTHON%

echo [1/5] Generate the npm lockfile from exact-pinned package.json
pushd frontend
if errorlevel 1 goto :frontend_failed
call npm install --package-lock-only --ignore-scripts --no-audit --no-fund
set "NPM_EXIT=%ERRORLEVEL%"
if not "%NPM_EXIT%"=="0" goto :npm_lock_failed
call npm ci --no-audit --no-fund
set "NPM_EXIT=%ERRORLEVEL%"
if not "%NPM_EXIT%"=="0" goto :npm_ci_failed
call npm audit --audit-level=high
set "NPM_EXIT=%ERRORLEVEL%"
popd
if not "%NPM_EXIT%"=="0" goto :audit_failed

echo [2/5] Install pip-tools for hash-lock generation
%PYTHON% -m pip install -r requirements-lock-tools.txt
if errorlevel 1 goto :piptools_failed

echo [3/5] Generate Python hash lock
%PYTHON% -m piptools compile --generate-hashes --allow-unsafe --resolver=backtracking --output-file requirements-hashed.lock.txt requirements.lock.txt
if errorlevel 1 goto :python_lock_failed

echo [4/5] Verify Python hash lock can be installed
%PYTHON% -m pip install --require-hashes -r requirements-hashed.lock.txt
if errorlevel 1 goto :hash_install_failed

echo [5/5] Verify manifests and lockfiles
%PYTHON% scripts\check_dependency_policy.py --strict
if errorlevel 1 goto :policy_failed

echo Lockfiles generated. Review and commit frontend\package-lock.json and requirements-hashed.lock.txt.
exit /b 0

:root_failed
echo ERROR: Could not enter project root.
exit /b 1
:missing_npm
echo ERROR: npm was not found. Install Node.js and npm.
exit /b 1
:missing_python
echo ERROR: Python Launcher py was not found and project .venv is absent.
exit /b 1
:missing_python_input
echo ERROR: requirements.in was not found.
exit /b 1
:missing_package_json
echo ERROR: frontend\package.json was not found.
exit /b 1
:frontend_failed
echo ERROR: Could not enter frontend directory.
exit /b 1
:npm_lock_failed
popd
echo ERROR: npm lockfile generation failed.
exit /b 1
:npm_ci_failed
popd
echo ERROR: npm ci failed.
exit /b 1
:audit_failed
echo ERROR: npm audit failed. Review the vulnerability report.
exit /b 1
:piptools_failed
echo ERROR: pip-tools installation failed.
exit /b 1
:python_lock_failed
echo ERROR: Python hash lock generation failed.
exit /b 1
:hash_install_failed
echo ERROR: Hash-locked Python installation verification failed.
exit /b 1
:policy_failed
echo ERROR: Dependency policy validation failed.
exit /b 1
