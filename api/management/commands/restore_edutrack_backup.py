from __future__ import annotations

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

from config.backup_utils import BackupFormatError, load_manifest, safe_member_name, verify_member


class Command(BaseCommand):
    help = "Tekshirilgan EduTrack backupini tiklaydi. Faqat servis to'xtatilgan paytda ishlating."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Backup .tar.gz fayli")
        parser.add_argument("--confirm-restore", action="store_true", help="Ma'lumotlarni almashtirishga rozilik.")
        parser.add_argument("--restore-media", action="store_true", help="Media papkasini ham atomik almashtirish.")

    def handle(self, *args, **options):
        if not options["confirm_restore"] or os.getenv("EDUTRACK_ALLOW_RESTORE", "False").lower() not in {"1", "true", "yes", "on"}:
            raise CommandError("Restore uchun --confirm-restore va EDUTRACK_ALLOW_RESTORE=True talab qilinadi.")
        source = Path(options["archive"]).expanduser().resolve()
        if not source.is_file():
            raise CommandError("Backup fayli topilmadi.")
        staging = None
        try:
            with tarfile.open(source, "r:gz") as archive:
                manifest, members = load_manifest(archive, max_total_size=int(settings.BACKUP_MAX_UNCOMPRESSED_BYTES))
                database_meta = manifest.get("database", {})
                vendor = database_meta.get("vendor")
                expected_database_file = {
                    "sqlite": "database/database.sqlite3",
                    "postgresql": "database/database.dump",
                }.get(vendor)
                if not expected_database_file or database_meta.get("file") != expected_database_file:
                    raise BackupFormatError("Database archive path or vendor is invalid.")
                database_member = verify_member(archive, members, database_meta)
                media_meta = manifest.get("media", {})
                if media_meta.get("included") and media_meta.get("file") != "media/media.tar.gz":
                    raise BackupFormatError("Media archive path is invalid.")
                media_member = verify_member(archive, members, media_meta) if media_meta.get("included") else None
                expected_names = {"manifest.json", expected_database_file}
                if media_meta.get("included"):
                    expected_names.add("media/media.tar.gz")
                if set(members) != expected_names:
                    raise BackupFormatError("Backup arxivida manifestda ko'rsatilmagan fayllar mavjud.")
                if options["restore_media"] and media_member is None:
                    raise BackupFormatError("Tanlangan backup ichida media fayllar yo'q.")
                # Fully validate and extract media into a staging directory BEFORE
                # changing the database. A malformed media tar must not leave a
                # partially restored database behind.
                if options["restore_media"]:
                    staging = self._prepare_media(archive, media_member)
                rollback_info = self._restore_database(archive, database_member, manifest.get("database", {}), source)
                if staging is not None:
                    try:
                        self._activate_media(staging)
                        staging = None
                    except Exception as media_error:
                        try:
                            self._rollback_database(rollback_info)
                        except Exception as rollback_error:
                            raise CommandError(
                                "Media tiklash muvaffaqiyatsiz va database rollback ham bajarilmadi. "
                                f"Qo'lda tiklash uchun rollback nusxasini tekshiring: {rollback_info}."
                            ) from rollback_error
                        raise CommandError("Media tiklash amalga oshmadi; database oldingi holatiga qaytarildi.") from media_error
        except (OSError, tarfile.TarError, BackupFormatError) as exc:
            raise CommandError(f"Restore amalga oshmadi: {exc}") from exc
        finally:
            if staging is not None and staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
        self.stdout.write(self.style.SUCCESS("Restore yakunlandi. Ilovani ishga tushirishdan oldin staging muhitida tekshiring."))

    def _restore_database(self, archive, member, metadata, source_archive):
        vendor = metadata.get("vendor")
        if vendor != connection.vendor:
            raise CommandError("Backup database turi joriy database turiga mos emas.")
        with tempfile.TemporaryDirectory(prefix="edutrack-restore-") as temporary:
            dump_path = Path(temporary) / Path(member.name).name
            stream = archive.extractfile(member)
            if stream is None:
                raise CommandError("Database backup o'qilmadi.")
            with stream, dump_path.open("wb") as out:
                shutil.copyfileobj(stream, out)
            if vendor == "sqlite":
                return self._restore_sqlite(dump_path)
            if vendor == "postgresql":
                return self._restore_postgres(dump_path, source_archive)
            raise CommandError("Qo'llab-quvvatlanmaydigan database turi.")

    def _restore_sqlite(self, dump_path):
        database_path = Path(connection.settings_dict["NAME"]).resolve()
        if database_path == dump_path:
            raise CommandError("Restore manbasi va maqsadi bir xil.")
        check_db = sqlite3.connect(f"file:{dump_path.as_posix()}?mode=ro", uri=True)
        try:
            result = check_db.execute("PRAGMA quick_check").fetchone()
            if not result or result[0] != "ok":
                raise CommandError("Backup SQLite integrity tekshiruvidan o'tmadi.")
        finally:
            check_db.close()

        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection.close()
        descriptor, rollback_name = tempfile.mkstemp(prefix=database_path.name + ".pre-restore-", dir=database_path.parent)
        os.close(descriptor)
        rollback_path = Path(rollback_name)
        existed_before = database_path.exists()
        if existed_before:
            source = None
            rollback = None
            try:
                source = sqlite3.connect(f"file:{database_path.as_posix()}?mode=ro", uri=True, timeout=30)
                rollback = sqlite3.connect(rollback_path)
                source.backup(rollback, pages=256, sleep=0.05)
                integrity = rollback.execute("PRAGMA quick_check").fetchone()
                if not integrity or integrity[0] != "ok":
                    raise CommandError("Restore oldidan SQLite rollback nusxasi tekshiruvdan o'tmadi.")
                try:
                    rollback_path.chmod(0o600)
                except OSError:
                    pass
            except sqlite3.Error as exc:
                rollback_path.unlink(missing_ok=True)
                raise CommandError("Restore oldidan SQLite rollback nusxasi olinmadi; restore bekor qilindi.") from exc
            except CommandError:
                rollback_path.unlink(missing_ok=True)
                raise
            finally:
                if rollback is not None:
                    rollback.close()
                if source is not None:
                    source.close()
        else:
            rollback_path.unlink(missing_ok=True)
        # Create the replacement with O_EXCL semantics in the DB directory so
        # a pre-existing symlink cannot redirect the copied database file.
        descriptor, temp_name = tempfile.mkstemp(prefix=database_path.name + ".restore-", dir=database_path.parent)
        temp_target = Path(temp_name)
        try:
            with os.fdopen(descriptor, "wb") as out, dump_path.open("rb") as source:
                shutil.copyfileobj(source, out)
                out.flush()
                os.fsync(out.fileno())
            try:
                temp_target.chmod(0o600)
            except OSError:
                pass
            os.replace(temp_target, database_path)
        finally:
            if temp_target.exists():
                temp_target.unlink()
        try:
            database_path.chmod(0o600)
        except OSError:
            pass
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(database_path) + suffix)
            if sidecar.exists():
                sidecar.unlink()
        if rollback_path.exists():
            self.stdout.write(f"Oldingi SQLite nusxasi saqlandi: {rollback_path}")
        return {"vendor": "sqlite", "database_path": database_path, "snapshot": rollback_path if rollback_path.exists() else None, "existed": existed_before}

    def _rollback_database(self, rollback_info):
        if not rollback_info:
            raise CommandError("Database rollback ma'lumoti mavjud emas.")
        if rollback_info["vendor"] == "sqlite":
            database_path = Path(rollback_info["database_path"])
            snapshot = rollback_info.get("snapshot")
            if snapshot is None:
                if database_path.exists():
                    database_path.unlink()
            else:
                descriptor, temp_name = tempfile.mkstemp(prefix=database_path.name + ".rollback-", dir=database_path.parent)
                temp_target = Path(temp_name)
                try:
                    with os.fdopen(descriptor, "wb") as out, Path(snapshot).open("rb") as source:
                        shutil.copyfileobj(source, out)
                        out.flush()
                        os.fsync(out.fileno())
                    temp_target.chmod(0o600)
                    os.replace(temp_target, database_path)
                finally:
                    if temp_target.exists():
                        temp_target.unlink()
            for suffix in ("-wal", "-shm"):
                sidecar = Path(str(database_path) + suffix)
                if sidecar.exists():
                    sidecar.unlink()
            return
        if rollback_info["vendor"] == "postgresql":
            self._run_pg_restore(Path(rollback_info["snapshot"]), rollback_info["database_name"])
            return
        raise CommandError("Database rollback turi noma'lum.")

    def _restore_postgres(self, dump_path, source_archive):
        executable = shutil.which("pg_restore")
        dump_executable = shutil.which("pg_dump")
        if not executable or not dump_executable:
            raise CommandError("pg_restore va pg_dump PostgreSQL client tools talab qilinadi.")
        db = connection.settings_dict
        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = str(db["PASSWORD"])
        options = db.get("OPTIONS", {})
        if options.get("sslmode"):
            env["PGSSLMODE"] = str(options["sslmode"])
        # Automatically preserve the target DB before destructive pg_restore.
        rollback_dir = source_archive.parent / "pre-restore"
        rollback_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if rollback_dir.is_symlink() or not rollback_dir.is_dir():
            raise CommandError("PostgreSQL rollback papkasi oddiy, xavfsiz katalog bo'lishi kerak.")
        try:
            rollback_dir.chmod(0o700)
        except OSError:
            pass
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        rollback_dump = rollback_dir / f"edutrack-pre-restore-{stamp}.dump"
        dump_command = [dump_executable, "--format=custom", "--no-owner", "--no-privileges", "--file", str(rollback_dump)]
        for flag, value in (("--host", db.get("HOST")), ("--port", db.get("PORT")), ("--username", db.get("USER")), ("--dbname", db.get("NAME"))):
            if value:
                dump_command.extend([flag, str(value)])
        try:
            snapshot = subprocess.run(dump_command, env=env, capture_output=True, text=True, timeout=900, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CommandError("Restore oldidan PostgreSQL rollback nusxasi olinmadi; restore bekor qilindi.") from exc
        if snapshot.returncode != 0 or not rollback_dump.is_file() or rollback_dump.stat().st_size == 0:
            raise CommandError("Restore oldidan PostgreSQL rollback nusxasi olinmadi; restore bekor qilindi.")
        try:
            rollback_dump.chmod(0o600)
        except OSError:
            pass
        command = [executable, "--clean", "--if-exists", "--no-owner", "--no-privileges", "--exit-on-error", "--dbname", str(db["NAME"])]
        for flag, value in (("--host", db.get("HOST")), ("--port", db.get("PORT")), ("--username", db.get("USER"))):
            if value:
                command.extend([flag, str(value)])
        command.append(str(dump_path))
        try:
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=1800, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CommandError("pg_restore ishga tushmadi yoki timeout yuz berdi.") from exc
        if result.returncode != 0:
            try:
                self._run_pg_restore(rollback_dump, db["NAME"])
            except Exception as rollback_error:
                raise CommandError(
                    f"PostgreSQL restore xato bilan tugadi va avtomatik rollback ham bajarilmadi. "
                    f"Saqlangan rollback: {rollback_dump}"
                ) from rollback_error
            raise CommandError("PostgreSQL restore xato bilan tugadi; eski database avtomatik qaytarildi.")
        return {"vendor": "postgresql", "snapshot": rollback_dump, "database_name": db["NAME"]}

    def _run_pg_restore(self, dump_path, database_name):
        executable = shutil.which("pg_restore")
        if not executable:
            raise CommandError("pg_restore topilmadi; PostgreSQL rollback bajarilmadi.")
        db = connection.settings_dict
        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["PGPASSWORD"] = str(db["PASSWORD"])
        options = db.get("OPTIONS", {})
        if options.get("sslmode"):
            env["PGSSLMODE"] = str(options["sslmode"])
        command = [executable, "--clean", "--if-exists", "--no-owner", "--no-privileges", "--exit-on-error", "--dbname", str(database_name)]
        for flag, value in (("--host", db.get("HOST")), ("--port", db.get("PORT")), ("--username", db.get("USER"))):
            if value:
                command.extend([flag, str(value)])
        command.append(str(dump_path))
        try:
            result = subprocess.run(command, env=env, capture_output=True, text=True, timeout=1800, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CommandError("pg_restore ishga tushmadi yoki timeout yuz berdi.") from exc
        if result.returncode != 0:
            raise CommandError("pg_restore bajarilmadi; database holatini qo'lda tekshiring.")

    def _prepare_media(self, archive, member):
        media_root = Path(settings.MEDIA_ROOT).resolve()
        parent = media_root.parent
        parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=".edutrack-media-restore-", dir=parent))
        try:
            stream = archive.extractfile(member)
            if stream is None:
                raise CommandError("Media backup o'qilmadi.")
            with stream, tarfile.open(fileobj=stream, mode="r:gz") as media_archive:
                total = 0
                seen = set()
                media_items = media_archive.getmembers()
                if len(media_items) > 100000:
                    raise CommandError("Media arxivida elementlar soni haddan tashqari ko'p.")
                for item in media_items:
                    path = safe_member_name(item.name)
                    if item.name in seen:
                        raise CommandError("Media arxivida takroriy yo'l mavjud.")
                    seen.add(item.name)
                    if item.issym() or item.islnk() or item.isdev() or item.isfifo() or not (item.isfile() or item.isdir()):
                        raise CommandError("Media arxivida xavfli yoki qo'llab-quvvatlanmaydigan element mavjud.")
                    total += max(0, item.size)
                    if total > int(getattr(settings, "BACKUP_MAX_UNCOMPRESSED_BYTES", 20 * 1024 * 1024 * 1024)):
                        raise CommandError("Media arxivi ruxsat etilgan ochilgan hajmdan katta.")
                    destination = staging.joinpath(*path.parts)
                    destination_resolved = destination.resolve()
                    if staging not in destination_resolved.parents and destination_resolved != staging:
                        raise CommandError("Media arxivida path traversal aniqlandi.")
                    if item.isdir():
                        destination.mkdir(parents=True, exist_ok=True)
                        continue
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    source = media_archive.extractfile(item)
                    if source is None:
                        raise CommandError("Media elementi o'qilmadi.")
                    with source, destination.open("xb") as out:
                        shutil.copyfileobj(source, out)
            return staging
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    def _activate_media(self, staging):
        media_root = Path(settings.MEDIA_ROOT).resolve()
        moved_old = None
        if media_root.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            moved_old = media_root.with_name(media_root.name + f".pre-restore-{stamp}")
            os.replace(media_root, moved_old)
        try:
            os.replace(staging, media_root)
        except Exception:
            if moved_old and moved_old.exists() and not media_root.exists():
                os.replace(moved_old, media_root)
            raise
        if moved_old:
            self.stdout.write(f"Oldingi media papkasi saqlandi: {moved_old}")
