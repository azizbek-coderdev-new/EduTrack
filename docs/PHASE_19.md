# EduTrack Phase 19 — Product completeness and admin operations

## Delivered in v0.9.9

### Admin management CRUD

- Groups support update and archive/reactivate. The DELETE route is an archive operation so membership and academic history remain intact.
- Subjects support update and guarded deletion. A subject referenced by a teaching assignment cannot be deleted.
- Teaching assignments support guarded deletion and safe relationship updates only before academic history exists. Existing schedule, material, assignment, attendance, or submission history blocks destructive removal.
- Schedule entries support edit and delete; model validation checks teacher/group/room time conflicts on update as well as creation.
- Group membership removal is exposed as a distinct admin-only action; linked academic records are not deleted.

### Search and pagination

- Admin group, subject, teaching-assignment and schedule lists support bounded `page` / `page_size` responses and server-side `q` filtering.
- Legacy array responses remain available to older clients that omit pagination parameters.
- The React admin screens use 25-row pages and retain a bounded 100-row option query for form selectors.

### Data retention and accessibility

- Added a read-only retention inventory command and an operator policy template. Academic data is never automatically deleted by this tool.
- Added mobile-responsive admin list controls, visible action labels and management status markers.
- Added optional Playwright browser smoke tests for admin create/search/archive workflows, mobile navigation and keyboard skip-link access.

## API additions

- `PATCH/PUT/DELETE /api/v1/admin/groups/<id>/`
- `PATCH/PUT/DELETE /api/v1/admin/subjects/<id>/`
- `PATCH/PUT/DELETE /api/v1/admin/teaching-assignments/<id>/`
- `PATCH/PUT/DELETE /api/v1/admin/schedule/<id>/`
- `DELETE /api/v1/admin/group-memberships/<id>/`
- Search/pagination query support for the four admin list endpoints.

All management detail endpoints remain administrator-only. A `409` response is returned when deletion would destroy or reassign academic history.

## Data retention command

`py -3 manage.py audit_data_retention` produces a read-only review inventory. It never deletes records. Default age thresholds are advisory, not institution policy. See `DATA_RETENTION_POLICY.md` before scheduling any retention work.

## Browser E2E

Install the optional E2E dependency and Chromium on a staging/QA machine:

```powershell
py -3 -m pip install -r requirements-e2e.txt
py -3 -m playwright install chromium
$env:EDUTRACK_BASE_URL = "https://staging.example.edu"
$env:EDUTRACK_ADMIN_USER = "<qa-admin>"
$env:EDUTRACK_ADMIN_PASSWORD = "<qa-password>"
py -3 -m unittest discover -s e2e -v
```

Use a disposable staging database. The test creates and archives a uniquely named group. Never point it at production.

## Verification in authoring environment

The authoring environment does not include Django or the frontend npm dependency tree. Python syntax compilation, dependency policy checks, standalone helper tests, React JSX transpilation (TypeScript parser), config lint and ZIP integrity checks are run here. Django migrations/tests and Vite production build must be run on the project workstation or connected CI runner before v1.0.0.
