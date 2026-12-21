import tarfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from config.backup_utils import BackupFormatError, load_manifest, validate_tar_members, verify_member


class Command(BaseCommand):
    help = "EduTrack backup arxivini checksum va xavfsiz arxiv tuzilmasi bo'yicha tekshiradi."

    def add_arguments(self, parser):
        parser.add_argument("archive", help="Backup .tar.gz fayli")

    def handle(self, *args, **options):
        path = Path(options["archive"]).expanduser().resolve()
        if not path.is_file() or path.stat().st_size <= 0:
            raise CommandError("Backup fayli topilmadi yoki bo'sh.")
        try:
            with tarfile.open(path, "r:gz") as archive:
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
                media = manifest.get("media", {})
                if media.get("included"):
                    if media.get("file") != "media/media.tar.gz":
                        raise BackupFormatError("Media archive path is invalid.")
                    media_member = verify_member(archive, members, media)
                    media_stream = archive.extractfile(media_member)
                    if media_stream is None:
                        raise BackupFormatError("Media backup cannot be read.")
                    with media_stream, tarfile.open(fileobj=media_stream, mode="r:gz") as media_archive:
                        validate_tar_members(
                            media_archive,
                            max_total_size=int(settings.BACKUP_MAX_UNCOMPRESSED_BYTES),
                            max_members=100000,
                        )
                elif "media/media.tar.gz" in members:
                    raise BackupFormatError("Manifest media arxivi kiritilmaganini aytadi, ammo u mavjud.")
                expected_names = {"manifest.json", expected_database_file}
                if media.get("included"):
                    expected_names.add("media/media.tar.gz")
                if set(members) != expected_names:
                    raise BackupFormatError("Backup arxivida manifestda ko'rsatilmagan fayllar mavjud.")
        except (OSError, tarfile.TarError, BackupFormatError) as exc:
            raise CommandError(f"Backup tekshiruvi muvaffaqiyatsiz: {exc}") from exc
        self.stdout.write(self.style.SUCCESS("Backup checksum va arxiv tuzilmasi to'g'ri."))
        created_at = manifest.get("created_at", "noma’lum")
        database_vendor = manifest.get("database", {}).get("vendor", "noma’lum")
        self.stdout.write(f"Yaratilgan vaqt: {created_at}")
        self.stdout.write(f"Database turi: {database_vendor}")
        self.stdout.write(f"Database hajmi: {database_member.size} bytes")
        self.stdout.write(f"Media kiritilgan: {'ha' if media.get('included') else 'yo‘q'}")
