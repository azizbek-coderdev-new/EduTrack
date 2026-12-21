# EduTrack dependency management

## Current policy

- Every direct npm dependency in `frontend/package.json` must use an exact semantic version; range prefixes such as `^`, `~`, `*` and `latest` are rejected.
- Python packages in `requirements.lock.txt` and `requirements.in` must use exact `==` pins.
- Once generated, `frontend/package-lock.json` must use lockfile version 3+ and its root direct dependencies must match `package.json`.
- Once generated, `requirements-hashed.lock.txt` is installed with pip's `--require-hashes` mode.
- CI checks known Python vulnerabilities with `pip-audit` and frontend vulnerabilities with `npm audit --audit-level=high`.
- Dependabot checks pip, npm, Docker and GitHub Actions manifests weekly.

## Bootstrap lockfiles on a network-connected development machine

Windows PowerShell or CMD:

```powershell
cmd /c scripts\bootstrap-lockfiles.cmd
```

Linux/macOS:

```bash
./scripts/bootstrap-lockfiles.sh
```

On Windows the bootstrap script automatically uses `.venv\Scripts\python.exe` when the project virtual environment exists. Otherwise it falls back to the Python Launcher (`py -3`). This keeps lock-generation tooling and hash-install verification isolated from the machine's global Python installation.

The bootstrap process:

1. Creates `frontend/package-lock.json` from exact direct package pins.
2. Runs `npm ci` to verify that clean installation matches the lockfile.
3. Runs `npm audit --audit-level=high`.
4. Installs the pinned pip-tools utility and generates `requirements-hashed.lock.txt` from the already resolved exact-version `requirements.lock.txt`.
5. Verifies the hash lock using `pip install --require-hashes`.
6. Runs `scripts/check_dependency_policy.py --strict`.

`requirements.in` is the direct-dependency input used when intentionally refreshing the version-pinned `requirements.lock.txt`. To update that version lock, first run `python -m piptools compile --allow-unsafe --resolver=backtracking --output-file requirements.lock.txt requirements.in`, review the transitive version changes, then run the bootstrap script to regenerate artifact hashes.

Review the generated lockfiles and commit both of them. Do not hand-edit integrity hashes. npm documents that `npm ci` requires a matching package lock and fails instead of silently rewriting it: https://docs.npmjs.com/cli/commands/npm-ci/.

## Local policy check

```bash
python scripts/check_dependency_policy.py
```

This command is offline. Before the generated lockfiles are committed, it exits successfully with explicit warnings. A final-release gate is strict:

```bash
python scripts/check_dependency_policy.py --strict
```

Strict mode fails until both lockfiles exist and match their source manifests.

## Security audits

Python:

```bash
python -m pip install -r requirements-audit-tools.txt
python -m pip_audit -r requirements.lock.txt
```

Frontend:

```bash
cd frontend
npm audit --audit-level=high
```

The CI workflow executes both commands. `pip-audit` checks Python requirements against published vulnerability advisories: https://github.com/pypa/pip-audit.

## CI and Docker fallback behavior

Until lockfiles are committed, CI and Docker emit a warning and use exact-version Python pins plus exact direct npm pins. Once lockfiles are committed, CI switches to `npm ci` and Docker uses `npm ci`; Python installation switches to `--require-hashes`.

Do not treat the fallback as a fully reproducible transitive dependency graph. The v1.0 release checklist must require strict dependency policy success.
