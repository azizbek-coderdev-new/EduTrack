from django.apps import AppConfig

class AssignmentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "assignments"
    verbose_name = "Topshiriqlar va baholash"

    def ready(self):
        from config.file_lifecycle import register_file_field_cleanup
        from .models import Assignment, Submission

        register_file_field_cleanup(Assignment, "attachment", dispatch_uid="assignments.assignment.attachment")
        register_file_field_cleanup(Submission, "attachment", dispatch_uid="assignments.submission.attachment")
