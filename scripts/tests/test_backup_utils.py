import io
import tarfile
import tempfile
import unittest
from pathlib import Path

from config.backup_utils import BackupFormatError, load_manifest, safe_member_name, select_retention_candidates, sha256_file, validate_tar_members, verify_member
from config.structured_logging import JSONFormatter


class BackupPathSafetyTests(unittest.TestCase):
    def test_backup_retention_keeps_newest_and_recent_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            now = 2_000_000_000.0
            files = []
            for index, age_days in enumerate((1, 10, 40, 50, 60)):
                path = root / f"backup-{index}.tar.gz"
                path.write_bytes(b"x")
                path.touch()
                timestamp = now - age_days * 86400
                import os
                os.utime(path, (timestamp, timestamp))
                files.append(path)
            expired = select_retention_candidates(files, now_timestamp=now, keep_days=30, keep_last=2)
            self.assertEqual({path.name for path in expired}, {"backup-2.tar.gz", "backup-3.tar.gz", "backup-4.tar.gz"})

    def test_backup_retention_rejects_zero_limits(self):
        with self.assertRaises(ValueError):
            select_retention_candidates([], now_timestamp=1, keep_days=0, keep_last=1)

    def test_safe_relative_posix_path_is_accepted(self):
        self.assertEqual(safe_member_name("materials/lesson.pdf").as_posix(), "materials/lesson.pdf")

    def test_path_traversal_and_platform_paths_are_rejected(self):
        for name in ("../secret", "/etc/passwd", "C:/Windows/system.ini", "a/../../b", "folder/stream:name", "a\\b", ""):
            with self.subTest(name=name), self.assertRaises(BackupFormatError):
                safe_member_name(name)

    def test_archive_links_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "links.tar"
            with tarfile.open(archive_path, "w") as archive:
                info = tarfile.TarInfo("media/link")
                info.type = tarfile.SYMTYPE
                info.linkname = "../../outside"
                archive.addfile(info)
            with tarfile.open(archive_path, "r") as archive:
                with self.assertRaises(BackupFormatError):
                    validate_tar_members(archive)

    def test_uncompressed_size_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "payload.tar"
            with tarfile.open(archive_path, "w") as archive:
                data = b"123456789"
                info = tarfile.TarInfo("media/data.bin")
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
            with tarfile.open(archive_path, "r") as archive:
                with self.assertRaises(BackupFormatError):
                    validate_tar_members(archive, max_total_size=4)

    def test_sha256_streaming_helper(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "value.txt"
            target.write_bytes(b"edutrack")
            import hashlib
            self.assertEqual(sha256_file(target), hashlib.sha256(b"edutrack").hexdigest())

    def test_manifest_checksum_round_trip(self):
        import hashlib
        import json
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "backup.tar"
            payload = b"sqlite snapshot"
            manifest = {
                "format_version": 1,
                "application": "EduTrack",
                "application_version": "0.9.8",
                "created_at": "2026-12-17T00:00:00+00:00",
                "database": {
                    "vendor": "sqlite", "file": "database/database.sqlite3",
                    "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                },
                "media": {"included": False, "file": "media/media.tar.gz", "bytes": 0, "sha256": ""},
            }
            with tarfile.open(archive_path, "w") as archive:
                manifest_bytes = json.dumps(manifest).encode("utf-8")
                info = tarfile.TarInfo("manifest.json")
                info.size = len(manifest_bytes)
                archive.addfile(info, io.BytesIO(manifest_bytes))
                info = tarfile.TarInfo("database/database.sqlite3")
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
            with tarfile.open(archive_path, "r") as archive:
                loaded, members = load_manifest(archive)
                member = verify_member(archive, members, loaded["database"])
                self.assertEqual(member.size, len(payload))

    def test_manifest_rejects_invalid_database_vendor_and_checksum_metadata(self):
        import json
        cases = [
            {"vendor": "other", "file": "database/database.sqlite3", "bytes": 3, "sha256": "0" * 64},
            {"vendor": "sqlite", "file": "database/database.sqlite3", "bytes": True, "sha256": "0" * 64},
            {"vendor": "sqlite", "file": "database/database.sqlite3", "bytes": 3, "sha256": "not-a-digest"},
        ]
        for database in cases:
            with self.subTest(database=database), tempfile.TemporaryDirectory() as folder:
                archive_path = Path(folder) / "backup.tar"
                manifest = {"format_version": 1, "application": "EduTrack", "application_version": "0.9.8", "created_at": "now", "database": database, "media": {"included": False, "bytes": 0, "sha256": ""}}
                raw = json.dumps(manifest).encode("utf-8")
                with tarfile.open(archive_path, "w") as archive:
                    info = tarfile.TarInfo("manifest.json"); info.size = len(raw)
                    archive.addfile(info, io.BytesIO(raw))
                with tarfile.open(archive_path, "r") as archive:
                    with self.assertRaises(BackupFormatError):
                        load_manifest(archive)

    def test_manifest_rejects_wrong_application_identity(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            archive_path = Path(folder) / "backup.tar"
            raw = json.dumps({"format_version": 1, "application": "Other"}).encode()
            with tarfile.open(archive_path, "w") as archive:
                info = tarfile.TarInfo("manifest.json")
                info.size = len(raw)
                archive.addfile(info, io.BytesIO(raw))
            with tarfile.open(archive_path, "r") as archive:
                with self.assertRaises(BackupFormatError):
                    load_manifest(archive)


    def test_json_formatter_masks_inline_credentials(self):
        import logging
        record = logging.LogRecord("ops", logging.INFO, __file__, 1, "smtp password=not-a-secret-to-log", (), None)
        record.request_id = "req-42"
        record.status_code = 503
        record.duration_ms = 12.345
        rendered = JSONFormatter().format(record)
        self.assertIn('"request_id":"req-42"', rendered)
        self.assertIn('"status_code":503', rendered)
        self.assertNotIn("not-a-secret-to-log", rendered)
        json_like = logging.LogRecord("ops", logging.INFO, __file__, 1, '{"password": "json-secret-value"}', (), None)
        self.assertNotIn("json-secret-value", JSONFormatter().format(json_like))


if __name__ == "__main__":
    unittest.main()
