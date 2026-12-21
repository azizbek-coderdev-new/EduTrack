# Upgrade v0.9.4 to v0.9.5

1. Stop Django and Vite.
2. Back up `.env`, database and `media/`.
3. Extract the v0.9.5 patch/full archive over the project root; preserve local data.
4. Apply the five additive index migrations with `py -3 manage.py migrate`:
   - `accounts.0003_user_role_name_index`
   - `accounts.0004_user_joined_date_index`
   - `assignments.0004_assignment_submission_query_indexes`
   - `assignments.0005_submission_status_submitted_date_index`
   - `academics.0006_learning_query_indexes`

   Together these migrations add 11 query indexes. They do not rewrite or delete learning records. On an existing v0.9.4 database, Django applies only the migrations not already recorded in `django_migrations`.
5. Backend dependencies remain exact-pinned in `requirements.lock.txt`; install only if updating the environment: `py -3 -m pip install -r requirements.lock.txt`.
6. Frontend direct versions are exact-pinned. A `package-lock.json` was not generated in the isolated environment because npm registry metadata was unavailable; do not run `npm ci` until a verified lockfile is committed.
7. Full target-Windows runtime checks are intentionally deferred until v1.0.0 feature completion. Run the release-check at the final pre-release gate.

Rollback by restoring the previous source archive and matching database/media backup. Do not attempt to reverse index migrations manually while the upgraded application is active.

## Periodic authentication-throttle cleanup

Run the following command daily (for example, with Windows Task Scheduler or cron) to remove expired hashed throttle buckets:

```powershell
py -3 manage.py cleanup_auth_rate_limits
```

For production behind a reverse proxy, configure trusted client-IP forwarding at the proxy rather than accepting arbitrary `X-Forwarded-For` values from clients. Also apply edge rate limiting to the login and password-reset routes.
