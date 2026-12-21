from django.core.management.base import BaseCommand, CommandError
from django.conf import settings

from academics.models import Material
from assignments.models import Assignment, Submission
from config.malware_scanning import scan_model_file


class Command(BaseCommand):
    help = "Scan pending or failed learning uploads with ClamAV; infected/unavailable files remain quarantined."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=500, help="Maximum number of records to scan (default: 500).")
        parser.add_argument("--include-infected", action="store_true", help="Also rescan records previously marked infected.")

    def handle(self, *args, **options):
        if not settings.CLAMAV_ENABLED:
            raise CommandError("CLAMAV_ENABLED=False. Uploads remain quarantined; configure ClamAV first.")
        limit = options["limit"]
        if not 1 <= limit <= 10000:
            raise CommandError("--limit 1 dan 10000 gacha bo‘lishi kerak.")

        statuses = ["PENDING", "ERROR"]
        if options["include_infected"]:
            statuses.append("INFECTED")
        targets = (
            (Material, "file", "O‘quv materiali"),
            (Assignment, "attachment", "Topshiriq"),
            (Submission, "attachment", "Yuborilgan ish"),
        )
        scanned = clean = infected = failed = 0
        remaining = limit
        for model, field_name, label in targets:
            queryset = model._base_manager.filter(scan_status__in=statuses).exclude(**{field_name: ""}).order_by("pk")
            for pk in list(queryset.values_list("pk", flat=True)[:remaining]):
                result = scan_model_file(model, pk, field_name)
                scanned += 1
                remaining -= 1
                if result.status == "CLEAN":
                    clean += 1
                elif result.status == "INFECTED":
                    infected += 1
                    self.stderr.write(f"{label} #{pk}: zararli fayl aniqlandi.")
                else:
                    failed += 1
                    self.stderr.write(f"{label} #{pk}: skanerlash bajarilmadi.")
            if remaining <= 0:
                break

        self.stdout.write(self.style.SUCCESS(
            f"Skanerlandi: {scanned}; xavfsiz: {clean}; zararli: {infected}; xato/karantinda: {failed}."
        ))
        if infected or failed:
            raise CommandError(f"{infected} ta zararli va {failed} ta tekshiruv xatosi bo‘lgan fayl karantinda qoldi.")
