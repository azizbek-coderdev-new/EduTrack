from django.contrib import admin

from .models import AuditEvent, OperationalAlert


@admin.register(OperationalAlert)
class OperationalAlertAdmin(admin.ModelAdmin):
    list_display = ("key", "consecutive_failures", "first_seen_at", "last_seen_at", "last_sent_at", "resolved_at")
    list_filter = ("resolved_at",)
    search_fields = ("key",)
    readonly_fields = ("key", "details", "first_seen_at", "last_seen_at", "last_sent_at", "resolved_at", "consecutive_failures")


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "method", "path", "status_code", "request_id")
    list_filter = ("method", "status_code")
    search_fields = ("path", "request_id", "actor__username")
    readonly_fields = ("request_id", "actor", "method", "path", "status_code", "created_at")
