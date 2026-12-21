# EduTrack v0.9.5 QA status

## Source inventory and checks

- 130 Django test methods are present in source (AST inventory). This is not a claim that Django tests were run.
- Python source files were parsed/compiled without syntax errors.
- React JSX/JavaScript source was parsed with the TypeScript parser.
- CSS, JSON and YAML configuration files were parsed. A final source audit also verified that internal migration dependencies resolve and source/package versions match.
- Migration dependencies and release script stage order were statically inspected.
- Production configuration validation scenarios and upload utility behavior were checked directly where possible.

## Direct utility cases executed in the authoring environment — 15/15 passed

- Valid PNG accepted.
- Valid JPEG accepted.
- Corrupt PNG with PNG signature rejected.
- Corrupt JPEG with JPEG signature rejected.
- JPEG content mislabeled as PNG rejected.
- UTF-16 text with BOM accepted.
- UTF-32 text with BOM accepted.
- NUL-containing binary text rejected.
- Valid PDF header accepted.
- Valid ZIP archive accepted and malformed ZIP rejected.
- Valid DOCX package accepted.
- Empty and oversized uploads rejected.
- High-compression ZIP archive rejected by expansion-ratio limits.

## Not executed here

The authoring environment does not have Django installed and npm registry access is unavailable. Consequently Django runtime tests, Vite production build, PostgreSQL integration, Docker image build and browser E2E were not executed here. The latest user-confirmed Windows baseline is v0.9.2 (93/93 tests, Vite build, migration check and static collection).

The user explicitly requested that their Windows testing be deferred until the v1.0.0 feature set is complete. The full v0.9.5+ suite will be run in the final release-preflight stage before calling the release ready.
