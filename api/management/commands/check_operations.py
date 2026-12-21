import json
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.db import DatabaseError, connection, transaction
from django.db.models import Count, Q
from django.utils import timezone

from academics.models import Material
from api.models import AuditEvent, OperationalAlert
from assignments.models import Assignment, Submission
from config.operations import backup_probe, media_probe, scanner_probe

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "EduTrack operatsion holatini tekshiradi va zarur bo'lsa ogohlantirish yuboradi."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Ogohlantirishlarni yozmasdan yoki yubormasdan tekshirish.")
        parser.add_argument("--fail-on-issues", action="store_true", help="Muammo topilsa exit code 1 qaytarish.")

    def handle(self, *args, **options):
        now = timezone.now()
        issues = {}
        database_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            database_ok = False
            issues["database_unavailable"] = "Ma'lumotlar bazasi bilan aloqa ishlamayapti."

        media = media_probe()
        if not media["ok"]:
            issues["media_unavailable"] = "Media saqlash joyiga yozib bo'lmayapti."
        elif media.get("free_bytes", 0) < int(settings.OPS_DISK_FREE_MIN_MB) * 1024 * 1024:
            issues["media_disk_low"] = "Media diskidagi bo'sh joy belgilangan chegaradan kam."

        scanner = scanner_probe()
        if not scanner["ok"]:
            issues["clamav_unavailable"] = "ClamAV skaneri javob bermayapti yoki o'chirilgan."

        backups = backup_probe()
        if backups["status"] == "missing":
            issues["backup_missing"] = "Backup omborida hali backup mavjud emas."
        elif backups["status"] == "unavailable":
            issues["backup_storage_unavailable"] = "Backup omboriga yozib bo'lmayapti."
        if (
            backups.get("free_bytes") is not None
            and backups["free_bytes"] < int(settings.OPS_DISK_FREE_MIN_MB) * 1024 * 1024
        ):
            issues["backup_disk_low"] = "Backup diskidagi bo'sh joy belgilangan chegaradan kam."
        if backups.get("latest_backup_age_hours") is not None and backups["latest_backup_age_hours"] > int(settings.OPS_BACKUP_MAX_AGE_HOURS):
            issues["backup_stale"] = f"Eng so'nggi backup {backups['latest_backup_age_hours']} soat oldin yaratilgan."

        cutoff = now - timedelta(minutes=int(settings.OPS_PENDING_AGE_MINUTES))
        counts = {"pending_or_error": 0, "stale_pending_or_error": 0, "infected": 0}
        models = (
            (Material, "created_at"),
            (Assignment, "created_at"),
            (Submission, "submitted_at"),
        )
        total = failures = 0
        if database_ok:
            for model, date_field in models:
                waiting = model.objects.filter(scan_status__in=["PENDING", "ERROR"])
                counts["pending_or_error"] += waiting.count()
                counts["stale_pending_or_error"] += waiting.filter(**{f"{date_field}__lte": cutoff}).count()
                counts["infected"] += model.objects.filter(scan_status="INFECTED").count()
            if counts["pending_or_error"] > int(settings.OPS_PENDING_UPLOAD_MAX):
                issues["upload_quarantine_backlog"] = (
                    f"Tekshiruvni kutayotgan yoki xatolikdagi fayllar soni: {counts['pending_or_error']}."
                )
            if counts["stale_pending_or_error"]:
                issues["upload_quarantine_stale"] = (
                    f"{counts['stale_pending_or_error']} ta fayl {settings.OPS_PENDING_AGE_MINUTES} daqiqadan ko'proq kutmoqda."
                )

            window_start = now - timedelta(hours=24)
            audit = AuditEvent.objects.filter(created_at__gte=window_start).aggregate(
                total=Count("id"), failed=Count("id", filter=Q(status_code__gte=500))
            )
            total = audit["total"] or 0
            failures = audit["failed"] or 0
            if total >= 20 and failures / total >= 0.10:
                issues["api_write_error_rate"] = f"Oxirgi 24 soatda mutatsion API yozuvlarida 5xx xatolik ulushi {failures}/{total}."

        snapshot = {
            "database": "unavailable" if "database_unavailable" in issues else "ok",
            "scanner": scanner["status"],
            "media": media["status"],
            "backups": backups["status"],
            "latest_backup_age_hours": backups.get("latest_backup_age_hours"),
            "backup_free_bytes": backups.get("free_bytes"),
            "media_free_bytes": media.get("free_bytes"),
            "uploads": counts,
            "mutating_api_24h": {"total": total, "http_5xx": failures},
            "issues": sorted(issues),
        }
        self.stdout.write(self.style.SUCCESS("Operatsion holat tekshirildi.") if not issues else self.style.WARNING("Operatsion muammolar aniqlandi."))
        self.stdout.write(json.dumps(snapshot, ensure_ascii=False, sort_keys=True))

        if not options["dry_run"]:
            if database_ok:
                self._update_alerts(issues, now)
            else:
                logger.error("operations_alert_database_unavailable", extra={"event": "operations_alert_database_unavailable"})
        if issues and options["fail_on_issues"]:
            raise SystemExit(1)

    def _update_alerts(self, issues, now):
        cooldown = timedelta(minutes=max(5, int(settings.OPS_ALERT_COOLDOWN_MINUTES)))
        for key, detail in issues.items():
            with transaction.atomic():
                alert, created = OperationalAlert.objects.select_for_update().get_or_create(
                    key=key,
                    defaults={"details": {"message": detail}, "consecutive_failures": 1},
                )
                if not created:
                    alert.details = {"message": detail}
                    alert.consecutive_failures += 1
                    alert.resolved_at = None
                    alert.save(update_fields=["details", "consecutive_failures", "resolved_at", "last_seen_at"])
                should_send = (
                    settings.OPS_ALERT_EMAIL_ENABLED
                    and settings.OPS_ALERT_EMAILS
                    and (alert.last_sent_at is None or now - alert.last_sent_at >= cooldown)
                )
                if should_send:
                    try:
                        sent = send_mail(
                            subject=f"[EduTrack] Operatsion ogohlantirish: {key}",
                            message=(
                                f"Muammo: {detail}\n"
                                f"Ketma-ket aniqlanishlar: {alert.consecutive_failures}\n"
                                f"Vaqt (UTC): {now.isoformat()}\n\n"
                                "Maxfiy ma'lumotlar va foydalanuvchi fayllari ushbu xabarga qo'shilmaydi."
                            ),
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=settings.OPS_ALERT_EMAILS,
                            fail_silently=False,
                        )
                    except Exception:
                        logger.exception("operations_alert_email_failed", extra={"event": "operations_alert_email_failed"})
                    else:
                        if sent:
                            alert.last_sent_at = now
                            alert.save(update_fields=["last_sent_at"])
                logger.warning(
                    "operations_alert_active",
                    extra={"event": "operations_alert_active", "alert_key": key, "details": detail},
                )

        active_keys = set(issues)
        for alert in OperationalAlert.objects.filter(resolved_at__isnull=True).exclude(key__in=active_keys):
            alert.resolved_at = now
            alert.consecutive_failures = 0
            alert.save(update_fields=["resolved_at", "consecutive_failures", "last_seen_at"])
            logger.info(
                "operations_alert_resolved",
                extra={"event": "operations_alert_resolved", "alert_key": alert.key},
            )
