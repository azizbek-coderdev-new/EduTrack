# EduTrack — Phase 3: React frontend + Django JSON API

## Completed in this iteration

- Added a dedicated React 19 + Vite frontend project under `frontend/`.
- Added a modern responsive UI for Student, Teacher and Admin roles.
- Added session-based login, registration and logout flows.
- Added a CSRF endpoint that returns a masked CSRF token while keeping the cookie HttpOnly.
- Added JSON API endpoints under `/api/v1/`.
- Added server-side role and ownership checks for submissions, grading, materials and teaching assignments.
- Added Admin UI flows for users, groups, subjects, group membership and teacher/course assignments.
- Added Teacher flows for task creation, material upload and submission grading.
- Added Admin schedule management and server-side schedule conflict validation.
- Configured Vite proxy for local development and a React production build directory.
- Updated the root Django route to serve the compiled React SPA when present, with the previous landing page as a fallback.
- Added API tests for login with CSRF, assignment submission, role restriction and grading.

## Architecture decision

React owns the client UI. Django owns sessions, permission checks, data validation and business logic. PostgreSQL remains the production database. This uses Django's built-in `JsonResponse`, session and CSRF features; Django REST Framework is not an MVP requirement and has not been added as a dependency.

## Static checks performed

- All Python source files compile/parse successfully.
- Vite configuration and API JavaScript pass Node syntax checks.
- React JSX files pass TypeScript transpilation syntax checks.
- API URL patterns reference functions that exist in `api/views.py`.

## Not yet verified in this environment

The execution environment cannot resolve `pypi.org` or `registry.npmjs.org`. Django, React and Vite dependencies therefore could not be downloaded here. For that reason:

- `python manage.py check` and Django test suite have not been run.
- `npm install` and `npm run build` have not been run.
- The API/UI integration has not yet been verified in a live browser.

Run the steps in the root `README.md` on a machine with package-registry access to complete these checks.

## Next iteration

- Add edit/deactivate actions for users and edit/delete for groups/subjects.
- Add schedule edit/delete and attendance management.
- Add notifications and report exports.
- Run end-to-end browser testing and prepare screenshots/demo presentation.
