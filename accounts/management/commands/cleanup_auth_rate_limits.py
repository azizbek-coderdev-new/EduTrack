from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import AuthRateLimit


def delete_expired_rate_limit_batch(batch_ids, cutoff):
    """Delete only rows that are still expired at deletion time.

    A login request may refresh a bucket after the cleanup command selects its
    primary key. Rechecking updated_at avoids deleting that newly active bucket.
    """
    with transaction.atomic():
        deleted, _details = AuthRateLimit.objects.filter(
            pk__in=batch_ids,
            updated_at__lt=cutoff,
        ).delete()
    return deleted


class Command(BaseCommand):
    help = "Remove expired authentication rate-limit buckets older than two days."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Show how many old throttle buckets would be removed without deleting them.",
        )
        parser.add_argument(
            "--batch-size", type=int, default=500,
            help="Maximum rows deleted per transaction (default: 500).",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        if batch_size < 1 or batch_size > 10000:
            raise CommandError("--batch-size must be between 1 and 10000.")

        cutoff = timezone.now() - timedelta(days=2)
        expired = AuthRateLimit.objects.filter(updated_at__lt=cutoff)
        count = expired.count()
        if options["dry_run"]:
            self.stdout.write(
                self.style.WARNING(
                    f"Dry run: {count} expired authentication throttle record(s) would be removed."
                )
            )
            return

        deleted = 0
        while True:
            batch_ids = list(expired.order_by("pk").values_list("pk", flat=True)[:batch_size])
            if not batch_ids:
                break
            deleted += delete_expired_rate_limit_batch(batch_ids, cutoff)

        self.stdout.write(self.style.SUCCESS(f"Removed {deleted} expired authentication throttle records."))
