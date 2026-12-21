# EduTrack v0.4 — React/API refinement

## This iteration

- React frontend and Django JSON API architecture retained and refined.
- Updated frontend dependency ranges to React 19.3.1, Vite 8.4.2, `@vitejs/plugin-react` 6.3.1 and Lucide React 1.93.0.
- Frontend Node engine requirement documented as Node.js 22.12 or newer.
- Backend dependency range updated to Django 5.2.20 LTS (Python 3.11+ compatibility).
- Fixed demo schedule so the same teacher and group do not receive two overlapping lessons.
- Added an API test for rejecting an overlapping schedule entry.
- Clarified the admin schedule endpoints and current architecture in the README.

## Static verification

- Python source files parse successfully.
- React JSX source parses through TypeScript's JSX transpiler.
- Vite config and API helper pass Node syntax checks.
- API URL references resolve to view functions.
- ZIP archive integrity is checked during packaging.

## Not run in this environment

The sandbox cannot resolve the PyPI or npm package registries. Dependency installation, Django system checks/tests, Vite production build and live browser integration have not been run. These must be completed on a computer with package registry access. See the root README for the exact Windows and Linux commands.

## Next development scope

- Update/deactivate users and edit/delete groups and subjects.
- Edit/delete schedule entries and implement attendance.
- Add notifications and report export.
- Run end-to-end tests and prepare the final demo and presentation.
