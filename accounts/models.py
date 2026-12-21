from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        TEACHER = "TEACHER", "O‘qituvchi"
        STUDENT = "STUDENT", "O‘quvchi"

    role = models.CharField(max_length=12, choices=Role.choices, default=Role.STUDENT)
    phone = models.CharField(max_length=25, blank=True)

    @property
    def display_name(self):
        full_name = self.get_full_name().strip()
        return full_name or self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        self.is_staff = self.role == self.Role.ADMIN
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            update_fields = set(update_fields)
            if update_fields.intersection({"role", "is_superuser"}):
                update_fields.add("is_staff")
            if "is_superuser" in update_fields and self.is_superuser:
                update_fields.add("role")
            kwargs["update_fields"] = update_fields
        super().save(*args, **kwargs)

    class Meta(AbstractUser.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=~Q(email=""),
                name="accounts_user_email_ci_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["role", "last_name", "first_name"], name="accounts_user_role_name_idx"),
            models.Index(fields=["date_joined"], name="accounts_user_joined_idx"),
        ]

    def has_perm(self, perm, obj=None):
        if self.is_active and self.role == self.Role.ADMIN:
            return True
        return super().has_perm(perm, obj)

    def has_module_perms(self, app_label):
        if self.is_active and self.role == self.Role.ADMIN:
            return True
        return super().has_module_perms(app_label)


class AuthRateLimit(models.Model):
    """Database-backed auth throttling bucket shared by all app workers.

    The key is an HMAC digest of scope, client address and identity. Raw IPs and
    email/username values are deliberately not stored in this table.
    """
    key = models.CharField(max_length=64, unique=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    window_started_at = models.DateTimeField(default=timezone.now)
    blocked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["updated_at"], name="accounts_authrate_updated_idx")]
        verbose_name = "Autentifikatsiya cheklovi"
        verbose_name_plural = "Autentifikatsiya cheklovlari"

    def __str__(self):
        return f"Auth rate limit {self.key[:10]}"
