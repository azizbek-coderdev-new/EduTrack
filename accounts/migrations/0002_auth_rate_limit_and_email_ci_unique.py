from django.db import migrations, models
from django.db.models import Count, Q
from django.db.models.functions import Lower
from django.utils import timezone


def reject_duplicate_emails(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    duplicates = (
        User.objects.exclude(email="")
        .annotate(normalized_email=Lower("email"))
        .values("normalized_email")
        .annotate(total=Count("pk"))
        .filter(total__gt=1)
        .order_by("normalized_email")
    )
    first = duplicates.first()
    if first:
        raise RuntimeError(
            "Cannot add case-insensitive unique email constraint: duplicate email "
            f"{first['normalized_email']!r} exists. Resolve duplicate user emails, then rerun migrate."
        )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.RunPython(reject_duplicate_emails, migrations.RunPython.noop),
        migrations.CreateModel(
            name="AuthRateLimit",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.CharField(max_length=64, unique=True)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("window_started_at", models.DateTimeField(default=timezone.now)),
                ("blocked_until", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Autentifikatsiya cheklovi",
                "verbose_name_plural": "Autentifikatsiya cheklovlari",
                "indexes": [models.Index(fields=["updated_at"], name="accounts_authrate_updated_idx")],
            },
        ),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                Lower("email"),
                condition=~Q(email=""),
                name="accounts_user_email_ci_unique",
            ),
        ),
    ]
