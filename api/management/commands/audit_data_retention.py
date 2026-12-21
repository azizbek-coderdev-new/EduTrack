"""Read-only inventory of records older than configurable review thresholds."""
import json
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db.models import Q

from accounts.models import AuthRateLimit, User
from academics.models import Announcement, AttendanceRecord, UserNotification
from api.models import AuditEvent
from assignments.models import Assignment, Submission


class Command(BaseCommand):
    help = "Show a read-only data-retention inventory; this command never deletes academic records."

    def add_arguments(self, parser):
        parser.add_argument("--inactive-users-days", type=int, default=365)
        parser.add_argument("--audit-days", type=int, default=180)
        parser.add_argument("--auth-buckets-days", type=int, default=30)
        parser.add_argument("--notifications-days", type=int, default=365)
        parser.add_argument("--learning-records-days", type=int, default=0,
                            help="Optional review threshold for old learning records; 0 disables this bucket.")
        parser.add_argument("--json", action="store_true", dest="as_json")

    def handle(self, *args, **options):
        thresholds = {
            "inactive_users_days": options["inactive_users_days"],
            "audit_days": options["audit_days"],
            "auth_buckets_days": options["auth_buckets_days"],
            "notifications_days": options["notifications_days"],
            "learning_records_days": options["learning_records_days"],
        }
        for name, value in thresholds.items():
            if value < 0 or value > 3650 or (name != "learning_records_days" and value == 0):
                raise CommandError(f"{name} qiymati ruxsat etilgan oraliqda emas (1–3650; learning 0 bilan o‘chiriladi).")

        now = timezone.now()
        report = {
            "generated_at": now.isoformat(),
            "mode": "read-only",
            "thresholds_days": thresholds,
            "buckets": [],
            "deletion_performed": False,
        }

        def add(key, label, queryset, threshold_days, date_field):
            cutoff = (timezone.localdate() - timedelta(days=threshold_days)) if date_field == "date" else now - timedelta(days=threshold_days)
            report["buckets"].append({
                "key": key,
                "label": label,
                "threshold_days": threshold_days,
                "older_than": cutoff.isoformat(),
                "count": queryset.filter(**{f"{date_field}__lt": cutoff}).count(),
                "action": "review_only",
            })

        inactive_cutoff = now - timedelta(days=thresholds["inactive_users_days"])
        inactive_count = User.objects.filter(is_active=False).filter(
            Q(last_login__lt=inactive_cutoff)
            | Q(last_login__isnull=True, date_joined__lt=inactive_cutoff)
        ).count()
        report["buckets"].append({
            "key": "inactive_users",
            "label": "Uzoq vaqt tizimga kirmagan faolsiz hisoblar",
            "threshold_days": thresholds["inactive_users_days"],
            "older_than": inactive_cutoff.isoformat(),
            "count": inactive_count,
            "action": "review_only",
        })
        add("audit_events", "Audit hodisalari", AuditEvent.objects.all(), thresholds["audit_days"], "created_at")
        add("auth_rate_limits", "Autentifikatsiya cheklov yozuvlari", AuthRateLimit.objects.all(),
            thresholds["auth_buckets_days"], "updated_at")
        add("notifications", "Bildirishnomalar", UserNotification.objects.all(),
            thresholds["notifications_days"], "created_at")
        if thresholds["learning_records_days"]:
            days = thresholds["learning_records_days"]
            add("announcements", "E’lonlar", Announcement.objects.all(), days, "created_at")
            add("assignments", "Topshiriqlar", Assignment.objects.all(), days, "created_at")
            add("submissions", "O‘quvchi ishlari", Submission.objects.all(), days, "submitted_at")
            add("attendance", "Davomat yozuvlari", AttendanceRecord.objects.all(), days, "date")

        if options["as_json"]:
            self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2))
            return
        self.stdout.write(self.style.SUCCESS("EduTrack data-retention inventory (READ ONLY)"))
        self.stdout.write(f"Generated: {report['generated_at']}")
        self.stdout.write("No records were changed or deleted.")
        for bucket in report["buckets"]:
            self.stdout.write(
                f"- {bucket['label']}: {bucket['count']} ta (>{bucket['threshold_days']} kun; review only)"
            )
