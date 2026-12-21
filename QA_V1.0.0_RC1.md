# EduTrack v1.0.0-rc1 — QA and release evidence

**Date:** 2026-12-17  
**Base:** v0.9.9  
**Candidate:** v1.0.0-rc1  
**Decision:** RELEASE CANDIDATE ONLY — NOT APPROVED FOR PRODUCTION

## Changes delivered

- Added a dependency-free release source/archive/patch validator.
- Added a deterministic full ZIP and root-relative patch packager based on the v0.9.9 archive, with stable ordering, timestamps and file modes.
- Added Windows smoke CI and a strict v1.0.0 tag workflow requiring genuine npm and Python hash lockfiles.
- Added final release artifact validation to CMD, PowerShell and POSIX release scripts.
- Added Playwright smoke coverage for the admin operations dashboard and optional Student/Teacher denials of admin UI/API access.
- Added the execution plan, sign-off record, candidate upgrade notes, release notes and rollback/release-gate guidance.
- Added no database migrations and no application runtime dependencies.

## Checks actually executed here

| Check | Result | Notes |
|---|---|---|
| v0.9.9 input archive CRC | PASS | Cleanly extracted and inspected |
| Django test source inventory | 153 methods | AST count across academics/accounts/api/assignments tests; not executed |
| Standard-library helper tests | 34/34 PASS | Backup/dependency/release artifact tests |
| Python compileall | PASS | Project Python source compiled |
| Playwright E2E file syntax | PASS | `py_compile`; browsers and staging not launched |
| React Vite config syntax | PASS | `node --check frontend/vite.config.js` |
| GitHub workflow YAML | 3/3 PASS | Parsed with PyYAML; no hosted workflow has run |
| Dependency policy | PASS WITH WARNINGS | Exact direct pins pass; real transitive lockfiles absent |
| Release source artifact policy | PASS WITH WARNINGS | Candidate source validated; missing lockfiles reported |
| Full ZIP validation | PASS WITH WARNINGS | 224 entries, CRC pass, no forbidden files/paths/links or local build/database artifacts |
| Patch ZIP validation | PASS WITH WARNINGS | 25 root-relative updated files, CRC pass |
| Patch overlay simulation | PASS | Applying patch to v0.9.9 produced exact content match for all 224 candidate files |
| Deterministic packager unit tests | 3/3 PASS | Runtime data exclusion, identical ZIP bytes and shell executable-bit preservation |
| SHA-256 manifest | PASS | Both generated ZIPs verified with `sha256sum -c` |

## Not run — do not interpret as PASS

- Django system checks, database migrations and the 153 Django application tests.
- Vite production build, `npm ci`, `npm audit`, `pip-audit` and registry-backed lock generation.
- Windows workstation release script and GitHub-hosted Windows workflow.
- Docker image/Compose build, PostgreSQL, SMTP and ClamAV production integration.
- Live Playwright E2E, student/teacher/admin browser workflows and assistive-technology review.
- Database + media restore rehearsal, failed-restore rollback, off-host encrypted backup and measured RPO/RTO.
- Institutional data-retention approval and formal security/operations sign-off.

## Environment constraints

The authoring runtime has Python 3.13.5 and Node.js 22.16.0. Django and frontend `node_modules` are absent; the package registry was unavailable during dependency setup. Docker and a Windows desktop are unavailable. `frontend/package-lock.json` and `requirements-hashed.lock.txt` were deliberately not fabricated. Their absence is a mandatory blocker for the strict final gate.

## Artifact identity

The exact generated ZIP checksums are recorded in `edutrack-v1.0.0-rc1-SHA256SUMS.txt` alongside the artifacts. Recompute and verify them after any change or transfer.

## Release decision

**NO-GO for production at this time.** The release candidate and update patch are packaged and pass static artifact checks. Do not tag or deploy `v1.0.0` until the strict dependency gate, Windows checks, staging integrations, role-based E2E, restore rehearsal and sign-off record all contain passing evidence for the exact final commit.
