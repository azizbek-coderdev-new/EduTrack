# Upgrade v0.9.9 → v1.0.0-rc1

- Candidate source introduces no Django schema migration and no new runtime Python/npm dependency.
- Back up and verify the database and `media/` before replacement.
- Stop web workers and scheduled jobs.
- Extract the candidate over a confirmed v0.9.9 source tree while preserving `.env`, database, `media/`, `backups/` and locally created dependency lockfiles.
- No data migration is required for RC1. Run the normal system/migration checks anyway.
- Run `python scripts/check_release_artifact.py --source .` and the project release-check script.
- Test the candidate in staging before production. This candidate is not production-approved.
