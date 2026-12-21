from django.conf import settings
from django.core.validators import FileExtensionValidator, RegexValidator
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.db import models
from config.upload_validation import validate_learning_upload

class StudyGroup(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Guruh"
        verbose_name_plural = "Guruhlar"

    def __str__(self):
        return f"{self.name} ({self.code})"

class Subject(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    color = models.CharField(max_length=7, default="#2563eb", validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Rang #RRGGBB formatida bo‘lishi kerak.")])

    class Meta:
        ordering = ["name"]
        verbose_name = "Fan"
        verbose_name_plural = "Fanlar"

    def __str__(self):
        return self.name

class GroupMembership(models.Model):
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name="memberships")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_memberships", limit_choices_to={"role": "STUDENT"})
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["group", "student"], name="unique_group_student")]
        ordering = ["student__last_name", "student__first_name"]
        verbose_name = "Guruh a’zoligi"
        verbose_name_plural = "Guruh a’zoliklari"

    def clean(self):
        super().clean()
        if self.student_id and self.student.role != "STUDENT":
            raise ValidationError({"student": "Guruhga faqat o‘quvchi biriktirilishi mumkin."})

    def __str__(self):
        return f"{self.student} — {self.group}"

class TeachingAssignment(models.Model):
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, related_name="teaching_assignments")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="teaching_assignments")
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teaching_assignments", limit_choices_to={"role": "TEACHER"})
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["group", "subject", "teacher"], name="unique_teaching_assignment")]
        ordering = ["group__name", "subject__name"]
        verbose_name = "Dars biriktiruvi"
        verbose_name_plural = "Dars biriktiruvlari"

    def clean(self):
        super().clean()
        if self.teacher_id and self.teacher.role != "TEACHER":
            raise ValidationError({"teacher": "Darsga faqat o‘qituvchi biriktirilishi mumkin."})

    def __str__(self):
        return f"{self.subject} — {self.group} ({self.teacher.display_name})"

class ScheduleEntry(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Dushanba"
        TUESDAY = 1, "Seshanba"
        WEDNESDAY = 2, "Chorshanba"
        THURSDAY = 3, "Payshanba"
        FRIDAY = 4, "Juma"
        SATURDAY = 5, "Shanba"
        SUNDAY = 6, "Yakshanba"

    teaching_assignment = models.ForeignKey(TeachingAssignment, on_delete=models.CASCADE, related_name="schedule_entries")
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["weekday", "start_time"]
        indexes = [models.Index(fields=["weekday", "start_time"], name="ac_schedule_day_start_idx")]
        verbose_name = "Dars jadvali"
        verbose_name_plural = "Dars jadvali"

    def clean(self):
        super().clean()
        if not all([self.teaching_assignment_id, self.weekday is not None, self.start_time, self.end_time]):
            return
        if self.end_time <= self.start_time:
            raise ValidationError({"end_time": "Dars tugash vaqti boshlanish vaqtidan keyin bo‘lishi kerak."})
        teaching = self.teaching_assignment
        conflict_condition = (
            Q(teaching_assignment__group_id=teaching.group_id)
            | Q(teaching_assignment__teacher_id=teaching.teacher_id)
        )
        # A physical room must not be assigned to two classes at the same time.
        if self.room.strip():
            conflict_condition |= Q(room__iexact=self.room.strip())
        conflicts = ScheduleEntry.objects.filter(
            weekday=self.weekday,
            start_time__lt=self.end_time,
            end_time__gt=self.start_time,
        ).filter(conflict_condition)
        if self.pk:
            conflicts = conflicts.exclude(pk=self.pk)
        if conflicts.exists():
            raise ValidationError({
                "teaching_assignment": "Bu guruh yoki o‘qituvchi uchun tanlangan vaqtda boshqa dars mavjud."
            })

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start_time} — {self.teaching_assignment}"

class Material(models.Model):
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
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    teaching_assignment = models.ForeignKey(TeachingAssignment, on_delete=models.CASCADE, related_name="materials")
    file = models.FileField(upload_to="materials/", validators=[FileExtensionValidator(["pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "jpg", "jpeg", "png"]), validate_learning_upload])
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="uploaded_materials")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["teaching_assignment", "created_at"], name="ac_material_teach_date_idx")]
        verbose_name = "O‘quv materiali"
        verbose_name_plural = "O‘quv materiallari"

    def __str__(self):
        return self.title

class Announcement(models.Model):
    title = models.CharField(max_length=180)
    body = models.TextField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="announcements")
    group = models.ForeignKey(StudyGroup, on_delete=models.CASCADE, null=True, blank=True, related_name="announcements", help_text="Bo‘sh qoldirilsa, barcha foydalanuvchilarga ko‘rinadi.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["group", "created_at"], name="ac_announce_group_date_idx")]
        verbose_name = "E’lon"
        verbose_name_plural = "E’lonlar"

    def __str__(self):
        return self.title


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Qatnashdi"
        ABSENT = "ABSENT", "Kelmagan"
        LATE = "LATE", "Kechikdi"
        EXCUSED = "EXCUSED", "Sababli"

    teaching_assignment = models.ForeignKey(
        TeachingAssignment, on_delete=models.CASCADE, related_name="attendance_records"
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="attendance_records",
        limit_choices_to={"role": "STUDENT"},
    )
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PRESENT)
    note = models.CharField(max_length=250, blank=True)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="marked_attendance"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "student__last_name", "student__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["teaching_assignment", "student", "date"],
                name="unique_student_lesson_attendance",
            )
        ]
        indexes = [
            models.Index(fields=["date", "status"], name="academics_att_date_status_idx"),
            models.Index(fields=["teaching_assignment", "date"], name="academics_att_teach_date_idx"),
            models.Index(fields=["student", "date"], name="academics_att_student_date_idx"),
        ]
        verbose_name = "Davomat"
        verbose_name_plural = "Davomat"

    def clean(self):
        super().clean()
        if self.student_id and self.student.role != "STUDENT":
            raise ValidationError({"student": "Davomat faqat o‘quvchi uchun belgilanadi."})
        if self.student_id and self.teaching_assignment_id:
            if not GroupMembership.objects.filter(
                student_id=self.student_id, group_id=self.teaching_assignment.group_id
            ).exists():
                raise ValidationError({"student": "O‘quvchi ushbu guruhga biriktirilmagan."})

    def __str__(self):
        return f"{self.student} — {self.date} — {self.get_status_display()}"


class UserNotification(models.Model):
    class Kind(models.TextChoices):
        ASSIGNMENT = "ASSIGNMENT", "Yangi topshiriq"
        GRADE = "GRADE", "Yangi baho"
        ANNOUNCEMENT = "ANNOUNCEMENT", "E’lon"
        ATTENDANCE = "ATTENDANCE", "Davomat"
        SYSTEM = "SYSTEM", "Tizim"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="sent_notifications",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.SYSTEM)
    title = models.CharField(max_length=180)
    body = models.CharField(max_length=500, blank=True)
    link = models.CharField(max_length=250, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "read_at", "created_at"], name="academics_notif_user_read_idx")]
        verbose_name = "Bildirishnoma"
        verbose_name_plural = "Bildirishnomalar"

    @property
    def is_read(self):
        return self.read_at is not None

    def __str__(self):
        return f"{self.recipient}: {self.title}"
