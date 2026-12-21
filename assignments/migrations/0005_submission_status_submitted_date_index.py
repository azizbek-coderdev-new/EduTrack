from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("assignments", "0004_assignment_submission_query_indexes"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="submission",
            index=models.Index(fields=["status", "submitted_at"], name="assign_sub_status_sub_date_idx"),
        ),
    ]
