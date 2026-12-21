$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $Root

# Prefer the project's virtual environment, then the Windows Python Launcher.
# This avoids the Microsoft Store "python.exe" alias on some Windows systems.
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
if (Test-Path $VenvPython) {
    $PythonExe = $VenvPython
    $PythonPrefixArgs = @()
}
else {
    $PyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($null -ne $PyLauncher) {
        $PythonExe = $PyLauncher.Source
        $PythonPrefixArgs = @('-3')
    }
    else {
        $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
        if ($null -eq $PythonCommand) {
            throw "Python topilmadi. Python Launcher (py) yoki .venv muhitini o'rnating."
        }
        $PythonExe = $PythonCommand.Source
        $PythonPrefixArgs = @()
    }
}

function Invoke-Python {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)
    $CommandArgs = @($PythonPrefixArgs) + @($Arguments)
    & $PythonExe @CommandArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Python buyruq bajarilmadi (exit code $LASTEXITCODE): $($Arguments -join ' ')"
    }
}

try {
    if (-not (Test-Path (Join-Path $Root '.env'))) {
        throw '`.env` topilmadi. Avval Copy-Item .env.example .env bajaring.'
    }

    Write-Host "Python interpreter: $PythonExe $($PythonPrefixArgs -join ' ')" -ForegroundColor DarkGray

    Write-Host '[1/13] Python dependency check' -ForegroundColor Cyan
    Invoke-Python -Arguments @('-m', 'pip', 'check')
    Invoke-Python -Arguments @('-c', "import django, reportlab, dotenv, psycopg, PIL; print('Django', django.get_version()); print('ReportLab', reportlab.Version); print('psycopg', psycopg.__version__); print('Pillow', PIL.__version__)")

    Write-Host '[2/13] Django system check' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'check')

    Write-Host '[3/13] Migration drift check' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'makemigrations', '--check', '--dry-run')

    Write-Host '[4/13] Unapplied migration check' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'migrate', '--check')

    Write-Host '[5/13] Backend test suite' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'test', '--verbosity', '2')

    Write-Host '[6/13] React production build' -ForegroundColor Cyan
    Push-Location (Join-Path $Root 'frontend')
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Vite build failed (exit code $LASTEXITCODE)." }
    }
    finally { Pop-Location }

    Write-Host '[7/13] Django static collection' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'collectstatic', '--noinput')

    Write-Host '[8/13] Audit retention dry-run' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'prune_audit_events', '--dry-run')
    Invoke-Python -Arguments @('manage.py', 'audit_data_retention', '--json')

    Write-Host '[9/13] Authentication throttle cleanup dry-run' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'cleanup_auth_rate_limits', '--dry-run')

    Write-Host '[10/13] Operational monitoring dry-run' -ForegroundColor Cyan
    Invoke-Python -Arguments @('manage.py', 'check_operations', '--dry-run')

    Write-Host '[11/13] Backup creation and integrity check' -ForegroundColor Cyan
    $BackupDir = Join-Path $env:TEMP 'edutrack-release-backup'
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
    Invoke-Python -Arguments @('manage.py', 'backup_edutrack', '--no-media', '--output-dir', $BackupDir)
    $BackupFile = Get-ChildItem -Path $BackupDir -Filter 'edutrack-backup-*.tar.gz' -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($null -eq $BackupFile) { throw 'Backup arxivi yaratilmadi.' }
    Invoke-Python -Arguments @('manage.py', 'verify_edutrack_backup', $BackupFile.FullName)
    Invoke-Python -Arguments @('manage.py', 'prune_edutrack_backups', '--directory', $BackupDir, '--keep-days', '1', '--keep-last', '1')

    Write-Host '[12/13] Dependency manifest policy and helper tests' -ForegroundColor Cyan
    Invoke-Python -Arguments @('scripts/check_dependency_policy.py')
    Invoke-Python -Arguments @('-m', 'unittest', 'discover', '-s', 'scripts/tests', '-p', 'test_*.py', '-v')

    if (-not (Test-Path (Join-Path $Root 'static/react-build/index.html'))) {
        throw 'React build index.html topilmadi: static/react-build/index.html'
    }
    Write-Host '[13/13] Release source artifact policy' -ForegroundColor Cyan
    Invoke-Python -Arguments @('scripts/check_release_artifact.py', '--source', '.', '--allow-runtime-data')

    Write-Host 'EduTrack release checks: PASS' -ForegroundColor Green
}
finally {
    Pop-Location
}
