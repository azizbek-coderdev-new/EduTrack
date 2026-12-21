from datetime import time
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from .models import GroupMembership, Material, ScheduleEntry, StudyGroup, Subject, TeachingAssignment


class AcademicAccessTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="teacher", password="StrongPass123!", role=User.Role.TEACHER
        )
        self.student = User.objects.create_user(
            username="student", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.other_student = User.objects.create_user(
            username="other", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.group = StudyGroup.objects.create(name="IT-01", code="IT01")
        self.other_group = StudyGroup.objects.create(name="IT-02", code="IT02")
        self.subject = Subject.objects.create(name="Informatika", code="INFO")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher
        )
        GroupMembership.objects.create(group=self.group, student=self.student)

    @override_settings(MEDIA_ROOT="/tmp/edutrack-test-media")
    def test_student_can_download_material_from_own_group(self):
        material = Material.objects.create(
            title="Dars konspekti",
            teaching_assignment=self.teaching,
            uploaded_by=self.teacher,
            file=SimpleUploadedFile("lesson.pdf", b"demo pdf", content_type="application/pdf"),
        )
        self.client.force_login(self.student)
        response = self.client.get(reverse("academics:material_download", args=[material.pk]))
        self.assertEqual(response.status_code, 423)
        material.scan_status = "CLEAN"
        material.save(update_fields=["scan_status"])
        response = self.client.get(reverse("academics:material_download", args=[material.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        response.close()

    def test_student_cannot_download_material_from_another_group(self):
        other_teaching = TeachingAssignment.objects.create(
            group=self.other_group, subject=self.subject, teacher=self.teacher
        )
        material = Material.objects.create(
            title="Yopiq material",
            teaching_assignment=other_teaching,
            uploaded_by=self.teacher,
            file=SimpleUploadedFile("private.pdf", b"private", content_type="application/pdf"),
        )
        self.client.force_login(self.student)
        response = self.client.get(reverse("academics:material_download", args=[material.pk]))
        self.assertEqual(response.status_code, 404)

    def test_group_membership_rejects_non_student(self):
        with self.assertRaises(ValidationError):
            membership = GroupMembership(group=self.group, student=self.teacher)
            membership.full_clean()

    def test_schedule_rejects_group_or_teacher_time_conflict(self):
        first = ScheduleEntry.objects.create(
            teaching_assignment=self.teaching,
            weekday=1,
            start_time=time(9, 0),
            end_time=time(10, 0),
        )
        second_group = StudyGroup.objects.create(name="IT-03", code="IT03")
        second_teaching = TeachingAssignment.objects.create(
            group=second_group, subject=self.subject, teacher=self.teacher
        )
        conflicting = ScheduleEntry(
            teaching_assignment=second_teaching,
            weekday=1,
            start_time=time(9, 30),
            end_time=time(10, 30),
        )
        with self.assertRaises(ValidationError):
            conflicting.full_clean()
