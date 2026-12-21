from django.contrib import admin
from config.admin_scanning import rescan_selected_uploads
from .models import Assignment, Submission

@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    scan_file_field = "attachment"
    actions = (rescan_selected_uploads,)
    list_display = ("title", "teaching_assignment", "due_at", "max_score", "is_published", "scan_status", "scan_scanned_at")
    list_filter = ("is_published", "due_at", "scan_status")
    search_fields = ("title", "description")
    readonly_fields = ("scan_status", "scan_scanned_at", "scan_engine", "scan_detail")

@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    scan_file_field = "attachment"
    actions = (rescan_selected_uploads,)
    list_display = ("assignment", "student", "status", "score", "scan_status", "scan_scanned_at", "submitted_at", "graded_at")
    list_filter = ("status", "scan_status")
    search_fields = ("student__username", "student__first_name", "assignment__title")
    readonly_fields = ("scan_status", "scan_scanned_at", "scan_engine", "scan_detail")
