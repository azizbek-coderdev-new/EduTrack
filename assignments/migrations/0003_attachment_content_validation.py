import config.upload_validation
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0005_material_content_validation"),
        ("assignments", "0002_submission_score_precision"),
    ]

    operations = [
        migrations.AlterField(
            model_name="assignment",
            name="attachment",
            field=models.FileField(
                blank=True,
                upload_to="assignment_files/",
                validators=[
                    django.core.validators.FileExtensionValidator([
                        "pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "png", "jpg", "jpeg"
                    ]),
                    config.upload_validation.validate_learning_upload,
                ],
            ),
        ),
        migrations.AlterField(
            model_name="submission",
            name="attachment",
            field=models.FileField(
                blank=True,
                upload_to="submissions/",
                validators=[
                    django.core.validators.FileExtensionValidator([
                        "pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "png", "jpg", "jpeg"
                    ]),
                    config.upload_validation.validate_learning_upload,
                ],
            ),
        ),
    ]
