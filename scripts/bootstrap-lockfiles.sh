#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

command -v npm >/dev/null 2>&1 || { echo "npm is required" >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "python3 is required" >&2; exit 1; }

printf '[1/5] Generate npm lockfile\n'
(
  cd frontend
  npm install --package-lock-only --ignore-scripts --no-audit --no-fund
  npm ci --no-audit --no-fund
  npm audit --audit-level=high
)

printf '[2/5] Install pip-tools\n'
python3 -m pip install -r requirements-lock-tools.txt
printf '[3/5] Generate Python hash lock\n'
python3 -m piptools compile --generate-hashes --allow-unsafe --resolver=backtracking --output-file requirements-hashed.lock.txt requirements.lock.txt
printf '[4/5] Verify hash lock\n'
python3 -m pip install --require-hashes -r requirements-hashed.lock.txt
printf '[5/5] Verify dependency policy\n'
python3 scripts/check_dependency_policy.py --strict
printf 'Lockfiles generated. Review and commit both lockfiles.\n'
