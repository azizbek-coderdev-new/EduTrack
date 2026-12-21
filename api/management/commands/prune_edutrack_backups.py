from __future__ import annotations

import re
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from config.backup_utils import select_retention_candidates

_BACKUP_NAME = re.compile(r"^edutrack-backup-\d{8}T\d{6}Z\.tar\.gz$")


class Command(BaseCommand):
    help = "Eski EduTrack backup arxivlarini retention siyosati bo'yicha tozalaydi (default: dry-run)."

    def add_arguments(self, parser):
        parser.add_argument("--directory", default=str(settings.BACKUP_ROOT))
        parser.add_argument("--keep-days", type=int, default=settings.BACKUP_RETENTION_DAYS)
        parser.add_argument("--keep-last", type=int, default=settings.BACKUP_RETENTION_MAX_COUNT)
        parser.add_argument("--execute", action="store_true", help="Faqat shu flag berilsa fayllar o'chiriladi.")

    def handle(self, *args, **options):
        if options["keep_days"] < 1 or options["keep_last"] < 1:
            raise CommandError("--keep-days va --keep-last musbat bo'lishi kerak.")
        directory = Path(options["directory"]).expanduser().resolve()
        if not directory.exists() or not directory.is_dir():
            self.stdout.write("Backup papkasi mavjud emas; o'chiriladigan arxiv yo'q.")
            return
        candidates = []
        for item in directory.iterdir():
            if item.is_symlink() or not item.is_file() or not _BACKUP_NAME.fullmatch(item.name):
                continue
            candidates.append(item)
        expired = select_retention_candidates(
            candidates,
            now_timestamp=time.time(),
            keep_days=options["keep_days"],
            keep_last=options["keep_last"],
        )
        if not expired:
            self.stdout.write(self.style.SUCCESS("Retention bo'yicha o'chiriladigan backup yo'q."))
            return
        for item in expired:
            if options["execute"]:
                item.unlink()
                self.stdout.write(f"O'chirildi: {item.name}")
            else:
                self.stdout.write(f"DRY-RUN: o'chirilishi mumkin: {item.name}")
        if not options["execute"]:
            self.stdout.write(self.style.WARNING("Hech narsa o'chirilmadi. Amalga oshirish uchun --execute qo'shing."))
