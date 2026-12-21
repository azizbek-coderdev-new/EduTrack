import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="AttendanceRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("date", models.DateField()),
                ("status", models.CharField(choices=[("PRESENT", "Qatnashdi"), ("ABSENT", "Kelmagan"), ("LATE", "Kechikdi"), ("EXCUSED", "Sababli")], default="PRESENT", max_length=10)),
                ("note", models.CharField(blank=True, max_length=250)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("marked_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="marked_attendance", to=settings.AUTH_USER_MODEL)),
                ("student", models.ForeignKey(limit_choices_to={"role": "STUDENT"}, on_delete=django.db.models.deletion.CASCADE, related_name="attendance_records", to=settings.AUTH_USER_MODEL)),
                ("teaching_assignment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance_records", to="academics.teachingassignment")),
            ],
            options={"verbose_name": "Davomat", "verbose_name_plural": "Davomat", "ordering": ["-date", "student__last_name", "student__first_name"]},
        ),
        migrations.CreateModel(
            name="UserNotification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("ASSIGNMENT", "Yangi topshiriq"), ("GRADE", "Yangi baho"), ("ANNOUNCEMENT", "E’lon"), ("ATTENDANCE", "Davomat"), ("SYSTEM", "Tizim")], default="SYSTEM", max_length=20)),
                ("title", models.CharField(max_length=180)),
                ("body", models.CharField(blank=True, max_length=500)),
                ("link", models.CharField(blank=True, max_length=250)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="sent_notifications", to=settings.AUTH_USER_MODEL)),
                ("recipient", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"verbose_name": "Bildirishnoma", "verbose_name_plural": "Bildirishnomalar", "ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="attendancerecord",
            constraint=models.UniqueConstraint(fields=("teaching_assignment", "student", "date"), name="unique_student_lesson_attendance"),
        ),
        migrations.AddIndex(
            model_name="attendancerecord",
            index=models.Index(fields=["date", "status"], name="academics_att_date_status_idx"),
        ),
        migrations.AddIndex(
            model_name="usernotification",
            index=models.Index(fields=["recipient", "read_at", "created_at"], name="academics_notif_user_read_idx"),
        ),
    ]
