import os
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.package_release import files_for_release, write_zip


class ReleasePackagerTests(unittest.TestCase):
    def test_release_file_selection_excludes_runtime_data_and_caches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text("print('ok')\n", encoding="utf-8")
            (root / ".env").write_text("SECRET_KEY=do-not-package", encoding="utf-8")
            (root / "media").mkdir()
            (root / "media/upload.pdf").write_bytes(b"private")
            (root / "pre-restore").mkdir()
            (root / "pre-restore/db.pre-restore-20261217.dump").write_bytes(b"backup")
            (root / "static/react-build").mkdir(parents=True)
            (root / "static/react-build/index.html").write_text("generated", encoding="utf-8")
            (root / "__pycache__").mkdir()
            (root / "__pycache__/module.pyc").write_bytes(b"cache")
            ca_bundle = root / ".venv/Lib/site-packages/pip/_vendor/certifi/cacert.pem"
            ca_bundle.parent.mkdir(parents=True)
            ca_bundle.write_text("public CA bundle", encoding="utf-8")
            (root / "db.sqlite3-wal").write_bytes(b"db sidecar")
            (root / ".coverage").write_bytes(b"coverage")
            selected = files_for_release(root)
            self.assertEqual(set(selected), {"app.py"})
            self.assertFalse(any(".venv" in name for name in selected))

    def test_zip_is_reproducible_across_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.txt"
            b = root / "b.txt"
            a.write_text("alpha\n", encoding="utf-8")
            b.write_text("beta\n", encoding="utf-8")
            files = {"a.txt": a, "b.txt": b}
            first = root / "first.zip"
            second = root / "second.zip"
            write_zip(first, files, prefix="edutrack-test")
            write_zip(second, files, prefix="edutrack-test")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as archive:
                self.assertEqual(archive.testzip(), None)
                self.assertEqual(archive.namelist(), ["edutrack-test/a.txt", "edutrack-test/b.txt"])

    @unittest.skipUnless(os.name == "posix", "POSIX executable mode metadata is not available on this platform")
    def test_zip_preserves_shell_script_executable_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "release-check.sh"
            script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            script.chmod(0o755)
            archive_path = root / "script.zip"
            write_zip(archive_path, {"scripts/release-check.sh": script})
            with zipfile.ZipFile(archive_path) as archive:
                mode = (archive.getinfo("scripts/release-check.sh").external_attr >> 16) & 0o777
            self.assertTrue(mode & stat.S_IXUSR)


if __name__ == "__main__":
    unittest.main()
