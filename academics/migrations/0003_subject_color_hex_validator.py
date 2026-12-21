import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("academics", "0002_attendance_notifications")]

    operations = [
        migrations.AlterField(
            model_name="subject",
            name="color",
            field=models.CharField(
                default="#2563eb", max_length=7,
                validators=[django.core.validators.RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Rang #RRGGBB formatida bo‘lishi kerak.")],
            ),
        ),
    ]
