#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo ".env topilmadi. Avval cp .env.example .env bajaring." >&2
  exit 1
fi

echo '[1/13] Python dependency check'
python -m pip check
python -c "import django, reportlab, dotenv, psycopg, PIL; print('Django', django.get_version()); print('ReportLab', reportlab.Version); print('psycopg', psycopg.__version__); print('Pillow', PIL.__version__)"

echo '[2/13] Django system check'
python manage.py check

echo '[3/13] Migration drift check'
python manage.py makemigrations --check --dry-run

echo '[4/13] Unapplied migration check'
python manage.py migrate --check

echo '[5/13] Backend test suite'
python manage.py test --verbosity 2

echo '[6/13] React production build'
(cd frontend && npm run build)

echo '[7/13] Django static collection'
python manage.py collectstatic --noinput
test -f static/react-build/index.html

echo '[8/13] Audit retention dry-run'
python manage.py prune_audit_events --dry-run
python manage.py audit_data_retention --json

echo '[9/13] Authentication throttle cleanup dry-run'
python manage.py cleanup_auth_rate_limits --dry-run

echo '[10/13] Operational monitoring dry-run'
python manage.py check_operations --dry-run

echo '[11/13] Backup creation and integrity check'
BACKUP_DIR="${TMPDIR:-/tmp}/edutrack-release-backup"
mkdir -p "$BACKUP_DIR"
python manage.py backup_edutrack --no-media --output-dir "$BACKUP_DIR"
BACKUP_FILE="$(ls -1t "$BACKUP_DIR"/edutrack-backup-*.tar.gz | head -n 1)"
python manage.py verify_edutrack_backup "$BACKUP_FILE"
python manage.py prune_edutrack_backups --directory "$BACKUP_DIR" --keep-days 1 --keep-last 1

echo '[12/13] Dependency manifest policy and helper tests'
python scripts/check_dependency_policy.py
python -m unittest discover -s scripts/tests -p 'test_*.py' -v

echo '[13/13] Release source artifact policy'
python scripts/check_release_artifact.py --source . --allow-runtime-data

echo 'EduTrack release checks: PASS'
