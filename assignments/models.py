from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator, MaxValueValidator
from django.db import models
from config.upload_validation import validate_learning_upload

class Assignment(models.Model):
    SCAN_STATUS_CHOICES = [
        ("PENDING", "Tekshiruvda"),
        ("CLEAN", "Xavfsiz"),
        ("INFECTED", "Zararli fayl"),
        ("ERROR", "Tekshiruv xatosi"),
    ]
    scan_status = models.CharField(max_length=12, choices=SCAN_STATUS_CHOICES, default="PENDING", db_index=True)
    scan_scanned_at = models.DateTimeField(null=True, blank=True)
    scan_engine = models.CharField(max_length=40, blank=True)
    scan_detail = models.CharField(max_length=180, blank=True)
    teaching_assignment = models.ForeignKey("academics.TeachingAssignment", on_delete=models.CASCADE, related_name="assignments")
    title = models.CharField(max_length=180)
    description = models.TextField()
    due_at = models.DateTimeField()
    max_score = models.PositiveSmallIntegerField(default=100, validators=[MinValueValidator(1), MaxValueValidator(10000)])
    attachment = models.FileField(upload_to="assignment_files/", blank=True, validators=[FileExtensionValidator(["pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "png", "jpg", "jpeg"]), validate_learning_upload])
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_assignments")
    created_at = models.DateTimeField(auto_now_add=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["due_at", "-created_at"]
        indexes = [models.Index(fields=["teaching_assignment", "is_published", "due_at"], name="assign_teach_pub_due_idx")]
        verbose_name = "Topshiriq"
        verbose_name_plural = "Topshiriqlar"

    def __str__(self):
        return self.title

class Submission(models.Model):
    SCAN_STATUS_CHOICES = [
        ("PENDING", "Tekshiruvda"),
        ("CLEAN", "Xavfsiz"),
        ("INFECTED", "Zararli fayl"),
        ("ERROR", "Tekshiruv xatosi"),
    ]
    scan_status = models.CharField(max_length=12, choices=SCAN_STATUS_CHOICES, default="PENDING", db_index=True)
    scan_scanned_at = models.DateTimeField(null=True, blank=True)
    scan_engine = models.CharField(max_length=40, blank=True)
    scan_detail = models.CharField(max_length=180, blank=True)
    class Status(models.TextChoices):
        SUBMITTED = "SUBMITTED", "Tekshirilmoqda"
        GRADED = "GRADED", "Baholangan"

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="submissions")
    answer_text = models.TextField(blank=True)
    attachment = models.FileField(upload_to="submissions/", blank=True, validators=[FileExtensionValidator(["pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "png", "jpg", "jpeg"]), validate_learning_upload])
    submitted_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SUBMITTED)
    score = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    graded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="graded_submissions")
    graded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["assignment", "student"], name="unique_assignment_student_submission")]
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["assignment", "status", "submitted_at"], name="assign_sub_status_date_idx"),
            models.Index(fields=["student", "status", "graded_at"], name="assign_sub_student_grade_idx"),
            models.Index(fields=["status", "submitted_at"], name="assign_sub_status_sub_date_idx"),
        ]
        verbose_name = "Yuborilgan ish"
        verbose_name_plural = "Yuborilgan ishlar"

    def __str__(self):
        return f"{self.student} — {self.assignment}"

    @property
    def percentage(self):
        if self.score is None or not self.assignment.max_score:
            return None
        return round(float(self.score) / self.assignment.max_score * 100, 1)
