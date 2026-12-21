@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
if errorlevel 1 goto :root_failed

if not exist ".env" goto :missing_env

set "PYTHON_CMD="
set "PYTHON_ARGS="

if exist ".venv\Scripts\python.exe" goto :use_venv
where py >nul 2>nul
if errorlevel 1 goto :try_python
set "PYTHON_CMD=py"
set "PYTHON_ARGS=-3"
goto :python_selected

:use_venv
set "PYTHON_CMD=.venv\Scripts\python.exe"
goto :python_selected

:try_python
where python >nul 2>nul
if errorlevel 1 goto :missing_python
set "PYTHON_CMD=python"

:python_selected
echo Python interpreter: %PYTHON_CMD% %PYTHON_ARGS%
if not exist "staticfiles" mkdir "staticfiles"

where npm >nul 2>nul
if errorlevel 1 goto :missing_npm

echo [1/13] Python dependency check
call "%PYTHON_CMD%" %PYTHON_ARGS% -m pip check
if errorlevel 1 goto :failed
call "%PYTHON_CMD%" %PYTHON_ARGS% -c "import django, reportlab, dotenv, psycopg, PIL; print('Django', django.get_version()); print('ReportLab', reportlab.Version); print('psycopg', psycopg.__version__); print('Pillow', PIL.__version__)"
if errorlevel 1 goto :failed

echo [2/13] Django system check
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py check
if errorlevel 1 goto :failed

echo [3/13] Migration drift check
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py makemigrations --check --dry-run
if errorlevel 1 goto :failed

echo [4/13] Unapplied migration check
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py migrate --check
if errorlevel 1 goto :failed

echo [5/13] Backend test suite
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py test --verbosity 2
if errorlevel 1 goto :failed

echo [6/13] React production build
pushd frontend
if errorlevel 1 goto :frontend_directory_failed
call npm run build
set "BUILD_EXIT=%ERRORLEVEL%"
popd
if not "%BUILD_EXIT%"=="0" goto :failed

echo [7/13] Django static collection
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py collectstatic --noinput
if errorlevel 1 goto :failed

echo [8/13] Audit retention dry-run
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py prune_audit_events --dry-run
if errorlevel 1 goto :failed
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py audit_data_retention --json
if errorlevel 1 goto :failed

echo [9/13] Authentication throttle cleanup dry-run
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py cleanup_auth_rate_limits --dry-run
if errorlevel 1 goto :failed

echo [10/13] Operational monitoring dry-run
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py check_operations --dry-run
if errorlevel 1 goto :failed

echo [11/13] Backup creation and integrity check
set "BACKUP_DIR=%TEMP%\edutrack-release-backup"
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py backup_edutrack --no-media --output-dir "%BACKUP_DIR%"
if errorlevel 1 goto :failed
set "BACKUP_FILE="
for /f "delims=" %%F in ('dir /b /a-d /o-d "%BACKUP_DIR%\edutrack-backup-*.tar.gz" 2^>nul') do if not defined BACKUP_FILE set "BACKUP_FILE=%BACKUP_DIR%\%%F"
if not defined BACKUP_FILE goto :failed
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py verify_edutrack_backup "%BACKUP_FILE%"
if errorlevel 1 goto :failed
call "%PYTHON_CMD%" %PYTHON_ARGS% manage.py prune_edutrack_backups --directory "%BACKUP_DIR%" --keep-days 1 --keep-last 1
if errorlevel 1 goto :failed

echo [12/13] Dependency manifest policy and helper tests
call "%PYTHON_CMD%" %PYTHON_ARGS% scripts\check_dependency_policy.py
if errorlevel 1 goto :failed
call "%PYTHON_CMD%" %PYTHON_ARGS% -m unittest discover -s scripts\tests -p test_*.py -v
if errorlevel 1 goto :failed

if not exist "static\react-build\index.html" goto :missing_react_build

echo [13/13] Release source artifact policy
call "%PYTHON_CMD%" %PYTHON_ARGS% scripts\check_release_artifact.py --source . --allow-runtime-data
if errorlevel 1 goto :failed

echo EduTrack release checks: PASS
exit /b 0

:missing_env
echo [ERROR] .env file is missing. Copy .env.example to .env first.
exit /b 1

:missing_python
echo [ERROR] Python was not found. Install the Python Launcher or create the .venv environment.
exit /b 1

:missing_npm
echo [ERROR] npm was not found. Install Node.js and npm, then reopen this terminal.
exit /b 1

:frontend_directory_failed
echo [ERROR] Frontend directory was not found.
exit /b 1

:missing_react_build
echo [ERROR] React build index.html was not created in static\react-build.
exit /b 1

:root_failed
echo [ERROR] Could not enter the project directory.
exit /b 1

:failed
echo EduTrack release checks: FAILED. Review the first error above.
exit /b 1
