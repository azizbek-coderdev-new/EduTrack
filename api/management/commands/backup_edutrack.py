from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from config.backup_utils import BACKUP_FORMAT_VERSION, sha256_file, validate_tar_members


class Command(BaseCommand):
    help = "EduTrack ma'lumotlar bazasi va media fayllarining tekshiriladigan backup arxivini yaratadi."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", default=str(settings.BACKUP_ROOT))
        parser.add_argument("--no-media", action="store_true", help="Faqat ma'lumotlar bazasini zaxiralash.")

    def handle(self, *args, **options):
        output_dir = Path(options["output_dir"]).expanduser().resolve()
        media_root = Path(settings.MEDIA_ROOT).resolve()
        if _is_relative_to(output_dir, media_root):
            raise CommandError("Backup papkasi MEDIA_ROOT ichida bo'lishi mumkin emas.")
        # Restrict a newly created output directory without unexpectedly
        # changing permissions on an existing operator-supplied directory.
        output_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        destination = output_dir / f"edutrack-backup-{stamp}.tar.gz"
        if destination.exists():
            raise CommandError("Shu nomdagi backup allaqachon mavjud.")

        with tempfile.TemporaryDirectory(prefix="edutrack-backup-") as temporary:
            work = Path(temporary)
            db_name = "database.sqlite3" if connection.vendor == "sqlite" else "database.dump"
            db_path = work / db_name
            self.stdout.write("Ma'lumotlar bazasi zaxiralanmoqda...")
            if connection.vendor == "sqlite":
                self._sqlite_backup(db_path)
            elif connection.vendor == "postgresql":
                self._postgres_backup(db_path)
            else:
                raise CommandError(f"Qo'llab-quvvatlanmaydigan DB turi: {connection.vendor}")

            database_meta = {
                "vendor": connection.vendor,
                "database_name": (Path(str(connection.settings_dict.get("NAME", ""))).name if connection.vendor == "sqlite" else str(connection.settings_dict.get("NAME", ""))),
                "file": f"database/{db_name}",
                "bytes": db_path.stat().st_size,
                "sha256": sha256_file(db_path),
            }

            media_path = work / "media.tar.gz"
            media_meta = {"included": not options["no_media"], "file": "media/media.tar.gz", "bytes": 0, "sha256": ""}
            if not options["no_media"]:
                self.stdout.write("Media fayllar zaxiralanmoqda...")
                self._media_backup(media_path, media_root)
                media_meta.update({"bytes": media_path.stat().st_size, "sha256": sha256_file(media_path)})

            manifest = {
                "format_version": BACKUP_FORMAT_VERSION,
                "application": "EduTrack",
                "application_version": (settings.BASE_DIR / "VERSION").read_text(encoding="utf-8").strip() if (settings.BASE_DIR / "VERSION").exists() else "unknown",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "database": database_meta,
                "media": media_meta,
                "restore_note": "Restore only after stopping application workers and verifying this archive.",
            }
            manifest_path = work / "manifest.json"
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary_archive = output_dir / (destination.name + ".tmp")
            old_umask = os.umask(0o077)
            try:
                with tarfile.open(temporary_archive, "w:gz", compresslevel=6) as archive:
                    archive.add(manifest_path, arcname="manifest.json", recursive=False)
                    archive.add(db_path, arcname=f"database/{db_name}", recursive=False)
                    if not options["no_media"]:
                        archive.add(media_path, arcname="media/media.tar.gz", recursive=False)
                with tarfile.open(temporary_archive, "r:gz") as check:
                    validate_tar_members(
                        check,
                        allowed_prefixes={"manifest.json", "database", "media"},
                        max_total_size=int(settings.BACKUP_MAX_UNCOMPRESSED_BYTES),
                        max_members=16,
                    )
                    media_check = check.extractfile("media/media.tar.gz") if not options["no_media"] else None
                    if media_check is not None:
                        with media_check, tarfile.open(fileobj=media_check, mode="r:gz") as nested:
                            validate_tar_members(
                                nested,
                                max_total_size=int(settings.BACKUP_MAX_UNCOMPRESSED_BYTES),
                                max_members=100000,
                            )
                os.replace(temporary_archive, destination)
                try:
                    destination.chmod(0o600)
                except OSError:
                    pass
            finally:
                os.umask(old_umask)
                if temporary_archive.exists():
                    temporary_archive.unlink()

        self.stdout.write(self.style.SUCCESS(f"Backup yaratildi: {destination}"))
        self.stdout.write(f"Hajmi: {destination.stat().st_size} bytes")
        self.stdout.write("Checksum: " + sha256_file(destination))

    def _sqlite_backup(self, target):
        source_name = connection.settings_dict.get("NAME")
        if not source_name or str(source_name) == ":memory:":
            raise CommandError("SQLite backup uchun faylli database kerak.")
        source_path = Path(source_name).resolve()
        if not source_path.is_file():
            raise CommandError("SQLite database fayli topilmadi.")
        try:
            source = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True, timeout=30)
            destination = sqlite3.connect(target)
            try:
                source.backup(destination, pages=256, sleep=0.05)
                check = destination.execute("PRAGMA quick_check").fetchone()
                if not check or check[0] != "ok":
                    raise CommandError("SQLite backup integrity tekshiruvidan o'tmadi.")
            finally:
                destination.close()
                source.close()
        except sqlite3.Error as exc:
            raise CommandError("SQLite backup yaratilmadi; database holatini tekshiring.") from exc

    def _postgres_backup(self, target):
        db = connection.settings_dict
        executable = shutil.which("pg_dump")
        if not executable:
            raise CommandError("pg_dump topilmadi. Backup uchun PostgreSQL client tools o'rnatilsin.")
        command = [executable, "--format=custom", "--no-owner", "--no-privileges", "--file", str(target)]
        for flag, value in (("--host", db.get("HOST")), ("--port", db.get("PORT")), ("--username", db.get("USER")), ("--dbname", db.get("NAME"))):
            if value:
                command.extend([flag, str(value)])
        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = str(db["PASSWORD"])
        options = db.get("OPTIONS", {})
        if options.get("sslmode"):
            env["PGSSLMODE"] = str(options["sslmode"])
        try:
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=900, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CommandError("pg_dump ishga tushmadi yoki timeout yuz berdi.") from exc
        if result.returncode != 0:
            # Do not print stderr: libpq diagnostics can include infrastructure details.
            raise CommandError("PostgreSQL backup muvaffaqiyatsiz tugadi. pg_dump va DB ulanishini tekshiring.")
        if not target.is_file() or target.stat().st_size == 0:
            raise CommandError("pg_dump bo'sh backup fayli yaratdi.")

    def _media_backup(self, target, media_root):
        media_root.mkdir(parents=True, exist_ok=True)
        total_bytes = 0
        entries = 0
        maximum = int(settings.BACKUP_MAX_UNCOMPRESSED_BYTES)
        with tarfile.open(target, "w:gz", compresslevel=6) as archive:
            for root, dirs, files in os.walk(media_root, followlinks=False):
                root_path = Path(root)
                for dirname in list(dirs):
                    item = root_path / dirname
                    if item.is_symlink():
                        raise CommandError("MEDIA_ROOT ichida symlink mavjud; xavfsiz backup uchun avval uni olib tashlang.")
                    entries += 1
                for filename in files:
                    item = root_path / filename
                    if item.is_symlink() or not item.is_file():
                        raise CommandError("MEDIA_ROOT ichida oddiy fayl bo'lmagan element topildi.")
                    total_bytes += item.stat().st_size
                    entries += 1
                    if total_bytes > maximum or entries > 100000:
                        raise CommandError("Media backup hajmi yoki fayllar soni belgilangan limitdan oshdi.")
                    relative = item.relative_to(media_root).as_posix()
                    archive.add(item, arcname=relative, recursive=False)


def _is_relative_to(path, parent):
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False
