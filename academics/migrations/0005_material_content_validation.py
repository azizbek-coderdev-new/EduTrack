import config.upload_validation
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0004_material_allow_zip"),
    ]

    operations = [
        migrations.AlterField(
            model_name="material",
            name="file",
            field=models.FileField(
                upload_to="materials/",
                validators=[
                    django.core.validators.FileExtensionValidator([
                        "pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "jpg", "jpeg", "png"
                    ]),
                    config.upload_validation.validate_learning_upload,
                ],
            ),
        ),
    ]
