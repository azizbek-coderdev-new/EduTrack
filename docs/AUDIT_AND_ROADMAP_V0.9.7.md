# EduTrack audit and roadmap — v0.9.7

## Scope

This phase closes the high-priority gap between upload-format validation and malware inspection. All three user-upload paths are covered: learning materials, assignment attachments and student submissions.

## Changes delivered

| Area | Change |
|---|---|
| ClamAV integration | Added a small Python-standard-library client for ClamAV's INSTREAM TCP protocol. No additional Python package is required. |
| Quarantine state | Added `PENDING`, `CLEAN`, `INFECTED` and `ERROR` state plus scan time, engine and bounded detail. |
| Upload lifecycle | New/replaced files enter quarantine; configured scanner responses update the state. Existing files are quarantined by migration. |
| Download enforcement | The shared private download helper allows only `CLEAN`; all other states receive HTTP 423. |
| Operations | Added pending-file scan management command and admin rescan actions/filters. |
| Runtime configuration | Production settings require an enabled, non-local ClamAV endpoint and valid limits. |
| Deployment | Added private ClamAV Compose service; ClamD port is not published. |
| Product UX | API and React/server-rendered screens display scan state and omit download links until clean. |

## Security decisions

- Scanner unavailability is not treated as a clean result; only new or replaced uploads are quarantined, while previously CLEAN files retain their recorded state.
- ClamAV errors, timeouts, unknown replies and oversize scan streams remain quarantined.
- The TCP scanner endpoint is only intended for a trusted private network because ClamD's protocol is unencrypted and unauthenticated.
- Old files are not grandfathered into `CLEAN`; they must be rescanned.
- Files remain in private media storage while quarantined; no public media route is added.

## Verification performed in the authoring environment

- Python AST syntax: 83 Python source files passed.
- JSON parsing: all repository JSON files passed.
- Dependency-policy helper tests: 10/10 passed.
- Exact Python dependency pins and exact npm direct pins: passed with warnings for missing genuine generated lockfiles.
- `node --check frontend/vite.config.js`: passed.
- React JSX parser and Compose/CI YAML syntax checks: passed.
- Isolated ClamAV protocol harness: 5/5 passed, including a concurrent attachment replacement case.
- 139 Django test methods are present in source; they were not executed.
- Django tests, migrations, Vite production build and ClamAV/Docker integration were not executed in this environment. Django is not installed in the authoring runtime, and Vite dependencies are absent (`vite: not found`).
- The user explicitly deferred Windows runtime testing until the v1.0.0 feature set is complete.

## Remaining work before v1.0.0

1. Run model migration drift checks and the full 139-method Django test suite on the target Windows environment.
2. Build the React frontend after a clean dependency installation and generate/review the real npm and Python hash lockfiles on a registry-connected machine.
3. Verify ClamAV container health, current signature database, explicit clean/infected/error outcomes, scanner outage behavior and admin recovery in Docker.
4. Run PostgreSQL migration/backup/restore, SMTP password-reset, HTTPS proxy, Docker non-root and role-based browser E2E checks.
5. Consider an asynchronous scan worker/queue if real upload volume or scanner latency makes synchronous scanning a bottleneck. Synchronous scanning is used in this version to avoid introducing an unverified job broker before the release gate.
6. Add operational alerts for repeated scan failures, scanner unavailability and quarantined-file backlog.

## Release decision

**v0.9.7 is a development build, not a production-approved release.** Static checks pass, but runtime QA and deployment integration remain open by user instruction until the v1.0.0 feature set is frozen.
