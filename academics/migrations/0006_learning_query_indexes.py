from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0005_material_content_validation"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="scheduleentry",
            index=models.Index(fields=["weekday", "start_time"], name="ac_schedule_day_start_idx"),
        ),
        migrations.AddIndex(
            model_name="material",
            index=models.Index(fields=["teaching_assignment", "created_at"], name="ac_material_teach_date_idx"),
        ),
        migrations.AddIndex(
            model_name="announcement",
            index=models.Index(fields=["group", "created_at"], name="ac_announce_group_date_idx"),
        ),
        migrations.AddIndex(
            model_name="attendancerecord",
            index=models.Index(fields=["teaching_assignment", "date"], name="academics_att_teach_date_idx"),
        ),
        migrations.AddIndex(
            model_name="attendancerecord",
            index=models.Index(fields=["student", "date"], name="academics_att_student_date_idx"),
        ),
    ]
