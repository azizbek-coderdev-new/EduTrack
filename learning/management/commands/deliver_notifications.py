import json
import logging
import os
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.utils import timezone
from learning.models import Delivery

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Send opted-in email and Telegram notifications from the delivery queue."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = max(1, min(options["limit"], 1000))
        sent = failed = 0
        rows = Delivery.objects.filter(sent_at__isnull=True, attempts__lt=5).select_related(
            "notification__recipient", "notification__recipient__notification_preference"
        ).order_by("id")[:limit]
        for row in rows:
            n = row.notification
            pref = getattr(n.recipient, "notification_preference", None)
            try:
                if row.channel == "email":
                    if not pref or not pref.email_enabled or not n.recipient.email:
                        raise ValueError("Email disabled or missing")
                    send_mail(n.title, n.body, settings.DEFAULT_FROM_EMAIL, [n.recipient.email], fail_silently=False)
                else:
                    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
                    if not token or not pref or not pref.telegram_enabled or not pref.telegram_chat_id:
                        raise ValueError("Telegram unavailable")
                    payload = json.dumps({"chat_id": pref.telegram_chat_id, "text": n.title + "\n" + n.body}).encode()
                    req = Request("https://api.telegram.org/bot" + token + "/sendMessage", data=payload,
                                  headers={"Content-Type": "application/json"}, method="POST")
                    with urlopen(req, timeout=10) as response:
                        if not json.load(response).get("ok"):
                            raise ValueError("Telegram delivery failed")
                row.sent_at = timezone.now()
                row.last_error = ""
                sent += 1
            except Exception as exc:
                row.last_error = type(exc).__name__[:180]
                failed += 1
                logger.warning("Notification delivery %s failed (%s)", row.pk, type(exc).__name__)
            row.attempts += 1
            row.save(update_fields=["sent_at", "last_error", "attempts"])
        self.stdout.write(f"sent={sent} failed={failed}")
