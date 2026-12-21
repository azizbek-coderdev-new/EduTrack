import uuid

from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    """Metadata for mutating API requests; never stores request bodies."""

    request_id = models.UUIDField(default=uuid.uuid4, editable=False, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_events",
    )
    method = models.CharField(max_length=8)
    path = models.CharField(max_length=255)
    status_code = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["created_at"], name="api_audit_created_idx"),
            models.Index(fields=["actor", "created_at"], name="api_audit_actor_created_idx"),
            models.Index(fields=["status_code", "created_at"], name="api_audit_status_created_idx"),
        ]
        verbose_name = "Audit hodisasi"
        verbose_name_plural = "Audit hodisalari"

    def __str__(self):
        return f"{self.method} {self.path} ({self.status_code})"


class OperationalAlert(models.Model):
    """State and cooldown metadata for scheduled operational notifications."""

    key = models.CharField(max_length=80, unique=True)
    details = models.JSONField(default=dict, blank=True)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    last_sent_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    consecutive_failures = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-last_seen_at"]
        verbose_name = "Operatsion ogohlantirish"
        verbose_name_plural = "Operatsion ogohlantirishlar"

    def __str__(self):
        return self.key
