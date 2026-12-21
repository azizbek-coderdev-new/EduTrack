# EduTrack v1.0.0 — Release sign-off record

Use this document only after tests are run against the exact candidate commit. Replace every `TBD`; attach logs and screenshots in the release evidence folder. Never include passwords, tokens, student records or private uploads in evidence.

## Build identity

- Version: `1.0.0`
- Candidate commit: `TBD`
- Build date (UTC): `TBD`
- Full ZIP SHA-256: `TBD`
- Patch ZIP SHA-256: `TBD`
- Python version: `TBD`
- Node version: `TBD`
- Django version: `TBD`
- PostgreSQL version: `TBD`

## Automated gates

| Gate | Evidence / run URL | Result | Reviewer |
|---|---|---|---|
| Strict dependency lock policy | TBD | NOT RUN | TBD |
| `pip-audit` | TBD | NOT RUN | TBD |
| `npm audit --audit-level=high` | TBD | NOT RUN | TBD |
| Django system checks | TBD | NOT RUN | TBD |
| Migration drift / upgrade | TBD | NOT RUN | TBD |
| Django tests | TBD | NOT RUN | TBD |
| Vite production build | TBD | NOT RUN | TBD |
| Windows release check | TBD | NOT RUN | TBD |
| Linux CI / container build | TBD | NOT RUN | TBD |
| Playwright role E2E | TBD | NOT RUN | TBD |
| Release artifact policy | TBD | NOT RUN | TBD |

## Production integration gates

| Area | Evidence | Result | Reviewer |
|---|---|---|---|
| PostgreSQL upgrade/read-write | TBD | NOT RUN | TBD |
| SMTP reset delivery and token expiry | TBD | NOT RUN | TBD |
| TLS proxy, CSRF, cookies and HSTS | TBD | NOT RUN | TBD |
| ClamAV signatures/quarantine/recovery | TBD | NOT RUN | TBD |
| Docker non-root/health/restart | TBD | NOT RUN | TBD |
| Backup checksum and off-host encryption | TBD | NOT RUN | TBD |
| Full restore and failed-restore rollback | TBD | NOT RUN | TBD |
| Backup scheduler, alerts and retention | TBD | NOT RUN | TBD |
| Accessibility and mobile review | TBD | NOT RUN | TBD |
| Institutional data-retention approval | TBD | NOT RUN | TBD |

## Recovery objectives

- Approved RPO: `TBD`
- Measured RPO: `TBD`
- Approved RTO: `TBD`
- Measured RTO: `TBD`
- Restore destination and isolation controls: `TBD`
- Backup encryption/key custody method: `TBD`

## Defect review

- Open Critical defects: `TBD`
- Open High defects: `TBD`
- Accepted Medium/Low risks and owners: `TBD`
- Rollback owner and procedure: `TBD`

## Final decision

- [ ] GO — all mandatory gates pass; production release approved.
- [ ] NO-GO — at least one mandatory gate is unverified or failed.

Release owner: `TBD`  
Security reviewer: `TBD`  
Operations reviewer: `TBD`  
Institutional data owner: `TBD`  
Decision timestamp (UTC): `TBD`

**A missing result is NOT RUN, never PASS.**
