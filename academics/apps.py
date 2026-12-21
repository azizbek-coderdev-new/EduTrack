from django.apps import AppConfig

class AcademicsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "academics"
    verbose_name = "Ta’lim jarayoni"

    def ready(self):
        from config.file_lifecycle import register_file_field_cleanup
        from .models import Material

        register_file_field_cleanup(Material, "file", dispatch_uid="academics.material.file")
