# EduTrack data retention policy — operator template

## Purpose and ownership

This document is an operational template, not legal advice or a claim that one retention period is valid for every school or jurisdiction. The institution that operates EduTrack must approve its own schedule, lawful basis, access roles, deletion requests, and exceptions before applying any destructive action.

A designated data owner should review the policy at least annually and whenever local education, privacy, safeguarding, tax, or records rules change.

## Data classes and safe defaults

| Data class | EduTrack examples | Default handling |
|---|---|---|
| Identity and access | User accounts, roles, login-throttle buckets | Disable accounts when access ends; retain identity records only as long as institution policy requires. Expired throttle buckets can be cleaned with the existing command. |
| Academic records | Enrolments, assignments, submissions, grades, attendance | Preserve by default. Do not automatically purge based only on age; apply an institution-approved schedule and legal hold process. |
| Communication | Announcements and notifications | Review retention needs separately from graded academic records. Notifications may be transient; announcements may form part of the institutional record. |
| Security metadata | Audit events and operational alerts | Use documented security/incident retention; retain only necessary metadata and avoid request bodies or credentials. |
| Uploaded files | Materials, assignment attachments, submissions | Retain with the academic record they support; quarantine/infected files follow incident handling and evidence-preservation rules. |
| Backups | Database and media archives | Use encrypted, access-restricted, off-host copies with a documented expiration and restore-test schedule. Backup expiration does not replace deletion from live systems. |

## Required operator decisions

Before enabling any scheduled deletion, record:

1. the approved retention period for each data class;
2. the event that starts the retention clock (course end, account closure, submission date, etc.);
3. records excluded by legal hold, appeal, safeguarding, or active investigation;
4. who may approve deletion and who executes it;
5. how deletion propagates to media, replicas, exports, and backup expiry;
6. how completion and exceptions are audited without copying personal data into logs.

## Read-only inventory

The command below reports counts older than review thresholds. It does not alter or delete any record:

```powershell
py -3 manage.py audit_data_retention
py -3 manage.py audit_data_retention --learning-records-days 1095 --json
```

The default 180-day audit / 365-day inactive-account / 30-day auth-bucket / 365-day notification values are **review thresholds only**, not automatic deletion rules. Learning-record counts are omitted unless `--learning-records-days` is set.

## Existing controlled cleanup

- `cleanup_auth_rate_limits` removes expired, hashed authentication throttle buckets.
- `prune_audit_events` uses its explicit 30–3650 day retention setting and supports `--dry-run`.
- `prune_edutrack_backups` is dry-run by default; actual removal requires `--execute`.

No command in this release automatically deletes assignments, submissions, grades, attendance, announcements, user accounts, or uploaded learning files.

## Deletion and restore safeguards

- Disable an account instead of deleting an identity that has academic or audit references.
- Archive groups by setting them inactive; do not hard-delete group history.
- Subject and teaching-assignment deletion is blocked while academic references exist.
- Before an approved deletion batch, create and verify a backup; document the request/approval and run a restore rehearsal for the relevant environment.
- Do not treat checksum verification as encryption or authenticity. Protect backups separately and limit access.
