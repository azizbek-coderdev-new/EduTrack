from .models import Delivery, NotificationPreference


def enqueue_deliveries(notifications):
    recipients = [n.recipient_id for n in notifications]
    prefs = {p.user_id: p for p in NotificationPreference.objects.filter(user_id__in=recipients)}
    rows = []
    for n in notifications:
        pref = prefs.get(n.recipient_id)
        if not pref:
            continue
        if pref.email_enabled:
            rows.append(Delivery(notification=n, channel="email"))
        if pref.telegram_enabled and pref.telegram_chat_id:
            rows.append(Delivery(notification=n, channel="telegram"))
    if rows:
        Delivery.objects.bulk_create(rows, ignore_conflicts=True)
