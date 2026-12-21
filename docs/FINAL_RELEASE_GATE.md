# EduTrack v1.0.0 final release gate

This gate is mandatory. A source ZIP existing, syntax checks passing or a green development build does not prove production readiness. The release decision must be supported by evidence for the exact tagged commit.

## 1. Reproducible dependencies and source artifacts

- `frontend/package-lock.json` exists, uses lockfile v3+, has integrity metadata and matches `frontend/package.json`.
- `requirements-hashed.lock.txt` exists, contains SHA-256 hashes for every resolved package and preserves all versions in `requirements.lock.txt`.
- `python scripts/check_dependency_policy.py --strict` passes.
- `python scripts/check_release_artifact.py --source . --require-lockfiles` passes.
- Final ZIP and patch ZIP pass `scripts/check_release_artifact.py --source . --archive <zip> --require-lockfiles` and SHA-256 verification.
- The release ZIP contains no `.env`, local database, media upload, backup, cache, symlink or private key.

Generate lockfiles only on a network-connected, trusted machine with the documented bootstrap. Never invent or hand-copy integrity hashes.

## 2. Windows final release command

Run on the target Windows workstation after installing the exact runtime dependencies and preparing a local `.env`:

```powershell
py -3 manage.py migrate
cmd /c scripts\release-check-final.cmd
```

The script runs Python dependency checks, Django checks, migration drift/unapplied migration checks, the complete Django suite, Vite production build, static collection, safe maintenance dry-runs, a backup creation/checksum verification, dependency policy, helper tests and release source artifact validation.

The GitHub `EduTrack Windows smoke checks` workflow provides an independent hosted Windows runner. The `EduTrack v1.0.0 strict release gate` workflow runs only after genuine lockfiles are present and requires the strict policy. A hosted runner is additional evidence, not a substitute for checking any institution-specific desktop/browser configuration.

## 3. Production integration gate

1. PostgreSQL migration from v0.9.9 and representative read/write workflow.
2. SMTP password-reset delivery, expiry, one-time use and failure alerts.
3. HTTPS reverse-proxy headers, CSRF origins, secure cookies and HSTS.
4. Docker image build, non-root process, persistent volumes, health checks and restart behavior.
5. Liveness/readiness after startup, database restart and proxy restart; JSON logs contain request IDs and omit credentials.
6. Backup/restore for database and media, checksum verification, failed restore rollback and an off-host encrypted copy. Prove restore into an isolated staging environment and record measured RPO/RTO.
7. Scheduled monitoring, SMTP alert cooldown/resolution, disk/quarantine thresholds and non-zero scheduler exit behavior.
8. Student, teacher and admin browser E2E, including cross-role data-denial tests and the admin operations dashboard.
9. Upload quarantine and antivirus operation: ClamAV connectivity/signature freshness, infected file quarantine, scanner unavailable behavior, previously CLEAN file behavior, and admin rescan recovery.
10. Verify ClamD TCP port is private to the Compose network and memory limits are adequate.
11. Mobile/responsive and accessibility review using keyboard-only navigation and assistive technology.
12. Institutional data-retention policy, backup expiry and deletion authority are explicitly approved by the data owner.

## 4. Release governance

- No open Critical or High severity issue.
- All mandatory rows in `docs/RELEASE_SIGNOFF_TEMPLATE.md` have evidence and reviewer names.
- Upgrade, rollback, backup and incident contacts are documented.
- GO/NO-GO is signed by release, security, operations and institutional data owners.

The full execution sequence and current work-in-progress are maintained in `docs/V1.0_RELEASE_PLAN.md`. Missing evidence must be recorded as **NOT RUN**, not PASS.
