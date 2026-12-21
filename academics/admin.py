from django.contrib import admin
from config.admin_scanning import rescan_selected_uploads
from .forms import ScheduleEntryForm
from .models import (
    Announcement, AttendanceRecord, GroupMembership, Material, ScheduleEntry,
    StudyGroup, Subject, TeachingAssignment, UserNotification,
)

@admin.register(StudyGroup)
class StudyGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "created_at")
    search_fields = ("name", "code")
    list_filter = ("is_active",)

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "code")
    search_fields = ("name", "code")

@admin.register(GroupMembership)
class GroupMembershipAdmin(admin.ModelAdmin):
    list_display = ("student", "group", "joined_at")
    search_fields = ("student__username", "student__first_name", "student__last_name", "group__name")
    list_filter = ("group",)

@admin.register(TeachingAssignment)
class TeachingAssignmentAdmin(admin.ModelAdmin):
    list_display = ("group", "subject", "teacher")
    list_filter = ("group", "subject", "teacher")

@admin.register(ScheduleEntry)
class ScheduleEntryAdmin(admin.ModelAdmin):
    form = ScheduleEntryForm
    list_display = ("teaching_assignment", "weekday", "start_time", "end_time", "room")
    list_filter = ("weekday",)

@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    scan_file_field = "file"
    actions = (rescan_selected_uploads,)
    list_display = ("title", "teaching_assignment", "uploaded_by", "scan_status", "scan_scanned_at", "created_at")
    list_filter = ("scan_status", "created_at")
    search_fields = ("title", "description", "uploaded_by__username")
    readonly_fields = ("scan_status", "scan_scanned_at", "scan_engine", "scan_detail")

@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "group", "created_at")
    search_fields = ("title", "body")

@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("date", "student", "teaching_assignment", "status", "marked_by")
    list_filter = ("date", "status", "teaching_assignment__group", "teaching_assignment__subject")
    search_fields = ("student__username", "student__first_name", "student__last_name")
    date_hierarchy = "date"

@admin.register(UserNotification)
class UserNotificationAdmin(admin.ModelAdmin):
    list_display = ("recipient", "kind", "title", "read_at", "created_at")
    list_filter = ("kind", "read_at", "created_at")
    search_fields = ("recipient__username", "title", "body")
