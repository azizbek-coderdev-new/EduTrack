from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0003_subject_color_hex_validator"),
    ]

    operations = [
        migrations.AlterField(
            model_name="material",
            name="file",
            field=models.FileField(
                upload_to="materials/",
                validators=[django.core.validators.FileExtensionValidator([
                    "pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "jpg", "jpeg", "png"
                ])],
            ),
        ),
    ]
