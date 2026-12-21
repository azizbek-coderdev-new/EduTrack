from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_auth_rate_limit_and_email_ci_unique"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="user",
            index=models.Index(fields=["role", "last_name", "first_name"], name="accounts_user_role_name_idx"),
        ),
    ]
