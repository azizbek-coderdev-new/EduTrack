from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from api.models import AuditEvent


def delete_old_audit_batch(batch_ids, cutoff):
    """Delete only events that remain outside retention at deletion time."""
    with transaction.atomic():
        deleted, _details = AuditEvent.objects.filter(
            pk__in=batch_ids,
            created_at__lt=cutoff,
        ).delete()
    return deleted


class Command(BaseCommand):
    help = "Delete audit metadata older than the configured retention period."

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=None,
            help="Retention period in days (default: AUDIT_LOG_RETENTION_DAYS).",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=1000,
            help="Maximum rows deleted per database batch (default: 1000).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report how many rows would be deleted without changing data.",
        )

    def handle(self, *args, **options):
        days = options["days"] if options["days"] is not None else settings.AUDIT_LOG_RETENTION_DAYS
        batch_size = options["batch_size"]
        if days < 30 or days > 3650:
            raise CommandError("--days must be between 30 and 3650.")
        if batch_size < 1 or batch_size > 10000:
            raise CommandError("--batch-size must be between 1 and 10000.")

        cutoff = timezone.now() - timedelta(days=days)
        old_events = AuditEvent.objects.filter(created_at__lt=cutoff)
        candidate_count = old_events.count()
        if options["dry_run"]:
            self.stdout.write(
                self.style.WARNING(
                    f"Dry run: {candidate_count} audit event(s) older than {days} days would be deleted."
                )
            )
            return

        deleted = 0
        # Small transactions avoid holding locks or a long-running transaction
        # while pruning a large audit table.
        while True:
            batch_ids = list(old_events.order_by("pk").values_list("pk", flat=True)[:batch_size])
            if not batch_ids:
                break
            deleted += delete_old_audit_batch(batch_ids, cutoff)

        self.stdout.write(
            self.style.SUCCESS(
                f"Deleted {deleted} audit event(s) older than {days} days."
            )
        )
