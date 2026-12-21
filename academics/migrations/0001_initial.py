# Initial academic domain models.
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="StudyGroup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True)),
                ("code", models.CharField(max_length=20, unique=True)),
                ("description", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"verbose_name": "Guruh", "verbose_name_plural": "Guruhlar", "ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Subject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True)),
                ("code", models.CharField(max_length=20, unique=True)),
                ("description", models.TextField(blank=True)),
                ("color", models.CharField(default="#2563eb", max_length=7)),
            ],
            options={"verbose_name": "Fan", "verbose_name_plural": "Fanlar", "ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="Announcement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=180)),
                ("body", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("author", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="announcements", to=settings.AUTH_USER_MODEL)),
                ("group", models.ForeignKey(blank=True, help_text="Bo‘sh qoldirilsa, barcha foydalanuvchilarga ko‘rinadi.", null=True, on_delete=django.db.models.deletion.CASCADE, related_name="announcements", to="academics.studygroup")),
            ],
            options={"verbose_name": "E’lon", "verbose_name_plural": "E’lonlar", "ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="GroupMembership",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("joined_at", models.DateTimeField(auto_now_add=True)),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="memberships", to="academics.studygroup")),
                ("student", models.ForeignKey(limit_choices_to={"role": "STUDENT"}, on_delete=django.db.models.deletion.CASCADE, related_name="group_memberships", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Guruh a’zoligi", "verbose_name_plural": "Guruh a’zoliklari", "ordering": ["student__last_name", "student__first_name"]},
        ),
        migrations.CreateModel(
            name="TeachingAssignment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="teaching_assignments", to="academics.studygroup")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="teaching_assignments", to="academics.subject")),
                ("teacher", models.ForeignKey(limit_choices_to={"role": "TEACHER"}, on_delete=django.db.models.deletion.CASCADE, related_name="teaching_assignments", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Dars biriktiruvi", "verbose_name_plural": "Dars biriktiruvlari", "ordering": ["group__name", "subject__name"]},
        ),
        migrations.CreateModel(
            name="ScheduleEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("weekday", models.PositiveSmallIntegerField(choices=[(0, "Dushanba"), (1, "Seshanba"), (2, "Chorshanba"), (3, "Payshanba"), (4, "Juma"), (5, "Shanba"), (6, "Yakshanba")])),
                ("start_time", models.TimeField()),
                ("end_time", models.TimeField()),
                ("room", models.CharField(blank=True, max_length=40)),
                ("teaching_assignment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="schedule_entries", to="academics.teachingassignment")),
            ],
            options={"verbose_name": "Dars jadvali", "verbose_name_plural": "Dars jadvali", "ordering": ["weekday", "start_time"]},
        ),
        migrations.CreateModel(
            name="Material",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=180)),
                ("description", models.TextField(blank=True)),
                ("file", models.FileField(upload_to="materials/", validators=[django.core.validators.FileExtensionValidator(["pdf", "doc", "docx", "ppt", "pptx", "txt", "jpg", "jpeg", "png"])])),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("teaching_assignment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="materials", to="academics.teachingassignment")),
                ("uploaded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="uploaded_materials", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "O‘quv materiali", "verbose_name_plural": "O‘quv materiallari", "ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="groupmembership",
            constraint=models.UniqueConstraint(fields=("group", "student"), name="unique_group_student"),
        ),
        migrations.AddConstraint(
            model_name="teachingassignment",
            constraint=models.UniqueConstraint(fields=("group", "subject", "teacher"), name="unique_teaching_assignment"),
        ),
    ]
