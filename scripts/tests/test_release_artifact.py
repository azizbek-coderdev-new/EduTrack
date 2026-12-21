import json
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.check_release_artifact import validate_patch_archive, validate_source_tree, validate_zip_archive


class ReleaseArtifactPolicyTests(unittest.TestCase):
    def make_source(self, root: Path):
        (root / "frontend").mkdir(parents=True)
        (root / "scripts").mkdir()
        (root / "docs").mkdir()
        (root / "VERSION").write_text("1.0.0-rc1\n", encoding="utf-8")
        (root / "README.md").write_text("readme", encoding="utf-8")
        (root / "SECURITY.md").write_text("security", encoding="utf-8")
        (root / "requirements.lock.txt").write_text("Django==5.2.20\n", encoding="utf-8")
        (root / "frontend/package.json").write_text(json.dumps({"version": "1.0.0-rc1"}), encoding="utf-8")
        (root / "scripts/check_dependency_policy.py").write_text("# checker\n", encoding="utf-8")
        (root / "docs/FINAL_RELEASE_GATE.md").write_text("gate", encoding="utf-8")
        (root / "docs/V1.0_RELEASE_PLAN.md").write_text("plan", encoding="utf-8")

    def test_source_accepts_consistent_rc_version_and_warns_for_missing_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_source(root)
            errors, warnings = validate_source_tree(root)
            self.assertEqual(errors, [])
            self.assertEqual(len(warnings), 1)
            self.assertIn("frontend/package-lock.json", warnings[0])

    def test_source_ignores_generated_virtualenv_but_still_rejects_project_private_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_source(root)
            ca_bundle = root / ".venv/Lib/site-packages/pip/_vendor/certifi/cacert.pem"
            ca_bundle.parent.mkdir(parents=True)
            ca_bundle.write_text("-----BEGIN CERTIFICATE-----\npublic CA bundle\n", encoding="utf-8")
            private_key = root / "deployment/tls-private.key"
            private_key.parent.mkdir(parents=True)
            private_key.write_text("-----BEGIN PRIVATE KEY-----\nsecret\n", encoding="utf-8")

            errors, _ = validate_source_tree(root)

            self.assertFalse(any("cacert.pem" in error for error in errors))
            self.assertTrue(any("deployment/tls-private.key" in error for error in errors))

    def test_source_rejects_version_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_source(root)
            (root / "frontend/package.json").write_text(json.dumps({"version": "0.9.9"}), encoding="utf-8")
            errors, _ = validate_source_tree(root)
            self.assertTrue(any("Version mismatch" in error for error in errors))

    def test_source_allows_local_runtime_data_only_when_requested(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_source(root)
            (root / "media").mkdir()
            (root / "media/upload.pdf").write_bytes(b"user data")
            (root / ".env").write_text("SECRET_KEY=private", encoding="utf-8")
            strict_errors, _ = validate_source_tree(root)
            self.assertTrue(any("media" in error for error in strict_errors))
            runtime_errors, _ = validate_source_tree(root, allow_runtime_data=True)
            self.assertEqual(runtime_errors, [])

    def test_zip_accepts_clean_single_root_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            self.make_source(source)
            archive_path = root / "edutrack-v1.0.0-rc1.zip"
            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for item in source.rglob("*"):
                    if item.is_file():
                        archive.write(item, "edutrack-v1.0.0-rc1/" + item.relative_to(source).as_posix())
            errors, _ = validate_zip_archive(archive_path, expected_version="1.0.0-rc1")
            self.assertEqual(errors, [])

    def test_zip_rejects_path_traversal_and_secret_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(archive_path, "w") as archive:
                archive.writestr("edutrack-v1.0.0-rc1/../.env", "SECRET_KEY=private")
                archive.writestr("edutrack-v1.0.0-rc1/pre-restore/backup.tar.gz", "private backup")
                archive.writestr("edutrack-v1.0.0-rc1/db.sqlite3-wal", "private db")
                archive.writestr("edutrack-v1.0.0-rc1/static/react-build/index.html", "generated bundle")
                archive.writestr("edutrack-v1.0.0-rc1/VERSION", "1.0.0-rc1")
                archive.writestr("edutrack-v1.0.0-rc1/frontend/package.json", json.dumps({"version": "1.0.0-rc1"}))
            errors, _ = validate_zip_archive(archive_path, expected_version="1.0.0-rc1")
            self.assertTrue(errors)
            self.assertTrue(any("private data or key file" in error for error in errors))
            self.assertTrue(any("generated build/cache directory" in error for error in errors))

    def test_zip_rejects_duplicate_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            self.make_source(source)
            archive_path = Path(tmp) / "duplicate.zip"
            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for item in source.rglob("*"):
                    if item.is_file():
                        name = "edutrack-v1.0.0-rc1/" + item.relative_to(source).as_posix()
                        archive.write(item, name)
                archive.writestr("edutrack-v1.0.0-rc1/README.md", "duplicate")
            errors, _ = validate_zip_archive(archive_path, expected_version="1.0.0-rc1")
            self.assertTrue(any("Duplicate ZIP member/path" in error for error in errors))

    def test_zip_rejects_symbolic_link_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            self.make_source(source)
            archive_path = Path(tmp) / "symlink.zip"
            with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for item in source.rglob("*"):
                    if item.is_file():
                        archive.write(item, "edutrack-v1.0.0-rc1/" + item.relative_to(source).as_posix())
                info = zipfile.ZipInfo("edutrack-v1.0.0-rc1/symlink")
                info.create_system = 3
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, "target")
            errors, _ = validate_zip_archive(archive_path, expected_version="1.0.0-rc1")
            self.assertTrue(any("Symlink in ZIP" in error for error in errors))

    def make_patch(self, archive_path: Path, *, extra_members=None):
        members = {
            "VERSION": "1.0.0-rc1\n",
            "README.md": "readme",
            "PATCH_INSTRUCTIONS.txt": "patch instructions",
            "frontend/package.json": json.dumps({"version": "1.0.0-rc1"}),
            "docs/UPGRADE_V0.9.9_TO_V1.0.0_RC1.md": "upgrade",
        }
        if extra_members:
            members.update(extra_members)
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, payload in members.items():
                archive.writestr(name, payload)

    def test_patch_accepts_root_relative_files_and_warns_for_missing_locks(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "patch.zip"
            self.make_patch(archive_path)
            errors, warnings = validate_patch_archive(archive_path, expected_version="1.0.0-rc1")
            self.assertEqual(errors, [])
            self.assertEqual(len(warnings), 1)
            self.assertIn("package-lock.json", warnings[0])

    def test_patch_rejects_private_data_and_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "bad-patch.zip"
            self.make_patch(archive_path, extra_members={"../.env": "SECRET_KEY=private", "media/upload.pdf": "private"})
            errors, _ = validate_patch_archive(archive_path, expected_version="1.0.0-rc1")
            self.assertTrue(any("Unsafe patch ZIP path" in error for error in errors))
            self.assertTrue(any("Forbidden patch ZIP member" in error for error in errors))

    def test_patch_strict_mode_requires_real_lockfiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive_path = Path(tmp) / "patch.zip"
            self.make_patch(archive_path)
            errors, _ = validate_patch_archive(archive_path, expected_version="1.0.0-rc1", require_lockfiles=True)
            self.assertTrue(any("generated reproducibility lockfiles" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
