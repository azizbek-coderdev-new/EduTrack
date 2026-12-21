# Phase 9 — Windows runtime QA corrections

The RC3 Windows run executed 56 tests and reported 53 pass, 2 fail, and 1 error. Root-cause review identified the failures as QA fixture/assertion problems:

- The two negative teacher-scope tests accidentally assigned the target group to the same teacher under test. Returning HTTP 201 was valid for that fixture. The updated fixture uses a distinct teacher and asserts the assignment relationship is absent.
- The protected material download returns a streaming `FileResponse`; the test previously tried to access `.content`. It now consumes `.streaming_content` and closes the response to release the file handle on Windows.
- Teacher/student test actors now use distinct test clients, with explicit `/auth/me/` role assertions.

No production authorization rule was loosened or bypassed. The production API already checks that the teacher owns the teaching assignment / is assigned to the requested group.

Run `cmd /c scripts\release-check.cmd` from the repository root. RC5 remains a release candidate until all 56 tests pass on Windows.
