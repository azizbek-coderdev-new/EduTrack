# Upgrade EduTrack v0.9.6 → v0.9.7

## 1. Protect existing data

- Back up the database and the full `media/` upload directory.
- Keep the existing `.env`; do not replace it with the example file.
- Extract the v0.9.7 source over the previous source tree or deploy the v0.9.7 image.

## 2. Configure ClamAV

For Docker Compose, copy `.env.production.example` to `.env`, replace every other production placeholder, and keep these values:

```env
CLAMAV_ENABLED=True
CLAMAV_HOST=clamav
CLAMAV_PORT=3310
CLAMAV_TIMEOUT=5
CLAMAV_CHUNK_SIZE=65536
FILE_SCAN_MAX_SIZE=10485760
```

The Compose file starts the official ClamAV service on the private Compose network. Do not publish its TCP port. The scanner is memory intensive; allocate at least 4 GB of memory to its container.

For local development, `.env.example` is the starting point. If ClamAV is disabled or unavailable, uploaded files remain quarantined and the protected download endpoints reject them. Do not manually change a scan state to `CLEAN`.

## 3. Apply migrations

Windows/local:

```powershell
py -3 manage.py migrate
```

Docker Compose:

```bash
docker compose config --quiet
docker compose up --build -d
```

The new additive migrations are:

- `academics.0007_material_malware_scan`
- `assignments.0006_upload_malware_scan`

All existing non-empty material/assignment/submission files become `PENDING`. This is intentional: their earlier validation only checked file format and did not include antivirus scanning.

## 4. Re-scan existing files

After the ClamAV service is healthy:

```powershell
py -3 manage.py scan_pending_uploads
```

or:

```bash
docker compose exec web python manage.py scan_pending_uploads
```

The command scans up to 500 files per run. Run it again while pending files remain. It exits with a non-zero status when an infected file or scan failure remains quarantined. To explicitly retry records previously marked infected after signature/policy updates, use `--include-infected`.

Administrators can also filter by scan state and manually rescan selected rows in Control Room → Materials, Assignments or Submissions.

## 5. Download behavior

Only `CLEAN` files can be downloaded. `PENDING`, `INFECTED` and `ERROR` return HTTP 423 and remain private. The web UI hides download actions and explains the waiting/blocked state. Replacing an attachment resets its scan state and triggers a new scan.

## 6. Verification policy

The user's Windows runtime tests remain deferred until the v1.0.0 feature set is complete. Before release, run the full Windows release-check, Docker/ClamAV integration, PostgreSQL/SMTP/HTTPS checks and browser E2E. See `docs/PHASE_17.md` and `docs/FINAL_RELEASE_GATE.md`.
