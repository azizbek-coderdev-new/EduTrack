from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("assignments", "0003_attachment_content_validation"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="assignment",
            index=models.Index(fields=["teaching_assignment", "is_published", "due_at"], name="assign_teach_pub_due_idx"),
        ),
        migrations.AddIndex(
            model_name="submission",
            index=models.Index(fields=["assignment", "status", "submitted_at"], name="assign_sub_status_date_idx"),
        ),
        migrations.AddIndex(
            model_name="submission",
            index=models.Index(fields=["student", "status", "graded_at"], name="assign_sub_student_grade_idx"),
        ),
    ]
