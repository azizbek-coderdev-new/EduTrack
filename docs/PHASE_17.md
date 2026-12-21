# EduTrack Phase 17 — Malware quarantine and ClamAV upload scanning

## Delivered in v0.9.7

- Added a shared ClamAV INSTREAM client without adding a Python package dependency.
- Added scan state, engine, timestamp and bounded result metadata to learning materials, assignment attachments and student submissions.
- Newly created/replaced files enter `PENDING`; only an explicit ClamAV `OK` result changes the state to `CLEAN`.
- `INFECTED`, `ERROR` and `PENDING` files remain quarantined. Protected download endpoints return HTTP 423 until a file is explicitly clean.
- Existing stored files are moved to `PENDING` by additive migrations and must be rescanned before download.
- Added admin status filters and a rescan action for all three upload models.
- Added `scan_pending_uploads` for retrying pending/error items and optional infected-file rescan.
- Production configuration refuses to start unless ClamAV is enabled and its private service endpoint is configured.
- Docker Compose includes the official ClamAV image on the private internal network; its TCP port is not published to the host.
- API and frontend material lists expose scan state and hide download links until clean.

## Scanner configuration

Required production settings:

```env
CLAMAV_ENABLED=True
CLAMAV_HOST=clamav
CLAMAV_PORT=3310
CLAMAV_TIMEOUT=5
FILE_SCAN_MAX_SIZE=10485760
```

ClamAV's official Docker image listens for `clamd` on TCP port 3310. Keep that unencrypted protocol on a trusted private network only. The official image includes the `clamd` and FreshClam daemons and periodically updates signatures. ClamAV signature databases need sufficient memory; allocate at least 4 GB to the scanner container for production use.

## Operations

- Pending/error upload scan: `py -3 manage.py scan_pending_uploads`
- Limit a recovery batch: `py -3 manage.py scan_pending_uploads --limit 200`
- Explicitly recheck previously infected files after signatures/policy have changed: `py -3 manage.py scan_pending_uploads --include-infected`
- Review states in Control Room → Materials, Assignments or Submissions. Admins can select rows and invoke the rescan action.

Do not manually set a file to `CLEAN`. A clean state must come from a successful scanner response. If ClamAV is unavailable, the new or replaced upload remains stored in quarantine for later retry and cannot be downloaded. Files already marked CLEAN remain downloadable; scanner outage does not revoke their previous scan result. Signature updates and malware detection are not a guarantee that every harmful file will be identified; users should still treat uploaded content as untrusted.

## Database upgrade

v0.9.7 adds additive migrations:
- `academics.0007_material_malware_scan`
- `assignments.0006_upload_malware_scan`

All previously stored non-empty uploads become `PENDING`. Run the scan command after the upgraded app is connected to ClamAV. Until each file is clean, downloads are blocked.

## Verification policy

The user's Windows runtime tests remain deferred until the v1.0.0 feature set is complete. Static checks and scanner unit tests in the authoring environment are not a substitute for Windows Django tests, ClamAV integration, Docker startup, PostgreSQL/SMTP checks or browser E2E.
