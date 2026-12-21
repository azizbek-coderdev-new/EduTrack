# Initial assignment and grading models.
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("academics", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Assignment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=180)),
                ("description", models.TextField()),
                ("due_at", models.DateTimeField()),
                ("max_score", models.PositiveSmallIntegerField(default=100, validators=[django.core.validators.MinValueValidator(1)])),
                ("attachment", models.FileField(blank=True, upload_to="assignment_files/", validators=[django.core.validators.FileExtensionValidator(["pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "png", "jpg", "jpeg"])])),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("is_published", models.BooleanField(default=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_assignments", to=settings.AUTH_USER_MODEL)),
                ("teaching_assignment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assignments", to="academics.teachingassignment")),
            ],
            options={"verbose_name": "Topshiriq", "verbose_name_plural": "Topshiriqlar", "ordering": ["due_at", "-created_at"]},
        ),
        migrations.CreateModel(
            name="Submission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("answer_text", models.TextField(blank=True)),
                ("attachment", models.FileField(blank=True, upload_to="submissions/", validators=[django.core.validators.FileExtensionValidator(["pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "png", "jpg", "jpeg"])])),
                ("submitted_at", models.DateTimeField(auto_now=True)),
                ("status", models.CharField(choices=[("SUBMITTED", "Tekshirilmoqda"), ("GRADED", "Baholangan")], default="SUBMITTED", max_length=12)),
                ("score", models.DecimalField(blank=True, decimal_places=2, max_digits=6, null=True)),
                ("feedback", models.TextField(blank=True)),
                ("graded_at", models.DateTimeField(blank=True, null=True)),
                ("assignment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="submissions", to="assignments.assignment")),
                ("graded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="graded_submissions", to=settings.AUTH_USER_MODEL)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="submissions", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Yuborilgan ish", "verbose_name_plural": "Yuborilgan ishlar", "ordering": ["-submitted_at"]},
        ),
        migrations.AddConstraint(
            model_name="submission",
            constraint=models.UniqueConstraint(fields=("assignment", "student"), name="unique_assignment_student_submission"),
        ),
    ]
