from datetime import timedelta
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from accounts.models import User
from academics.models import GroupMembership, StudyGroup, Subject, TeachingAssignment
from assignments.models import Assignment, Submission

class EduTrackWorkflowTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username="teacher", password="StrongPass123!", role=User.Role.TEACHER, first_name="Teacher")
        self.student = User.objects.create_user(username="student", password="StrongPass123!", role=User.Role.STUDENT, first_name="Student")
        self.other_student = User.objects.create_user(username="other", password="StrongPass123!", role=User.Role.STUDENT)
        self.other_teacher = User.objects.create_user(username="other-teacher", password="StrongPass123!", role=User.Role.TEACHER)
        self.group = StudyGroup.objects.create(name="IT-01", code="IT01")
        self.other_group = StudyGroup.objects.create(name="IT-02", code="IT02")
        self.subject = Subject.objects.create(name="Informatika", code="INFO")
        self.teaching = TeachingAssignment.objects.create(group=self.group, subject=self.subject, teacher=self.teacher)
        self.assignment = Assignment.objects.create(
            teaching_assignment=self.teaching,
            title="Python basics",
            description="Amaliy mashq",
            due_at=timezone.now() + timedelta(days=2),
            max_score=100,
            created_by=self.teacher,
        )
        GroupMembership.objects.create(group=self.group, student=self.student)

    def test_student_can_submit_assignment(self):
        self.client.login(username="student", password="StrongPass123!")
        response = self.client.post(reverse("assignments:detail", args=[self.assignment.pk]), {"answer_text": "print('hello')"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Submission.objects.filter(assignment=self.assignment, student=self.student).exists())

    def test_student_cannot_open_another_groups_assignment(self):
        other_teaching = TeachingAssignment.objects.create(group=self.other_group, subject=self.subject, teacher=self.teacher)
        other_assignment = Assignment.objects.create(
            teaching_assignment=other_teaching, title="Private task", description="No access",
            due_at=timezone.now() + timedelta(days=2), created_by=self.teacher,
        )
        self.client.login(username="student", password="StrongPass123!")
        response = self.client.get(reverse("assignments:detail", args=[other_assignment.pk]))
        self.assertEqual(response.status_code, 302)

    def test_student_cannot_access_teacher_grading_page(self):
        self.client.login(username="student", password="StrongPass123!")
        response = self.client.get(reverse("assignments:grade", args=[999]))
        self.assertEqual(response.status_code, 302)

    def test_different_teacher_cannot_grade_submission(self):
        submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Javob"
        )
        self.client.force_login(self.other_teacher)
        response = self.client.get(reverse("assignments:grade", args=[submission.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("assignments:submissions"))

    @override_settings(MEDIA_ROOT="/tmp/edutrack-assignment-test-media")
    def test_student_cannot_download_another_groups_task_attachment(self):
        other_teaching = TeachingAssignment.objects.create(
            group=self.other_group, subject=self.subject, teacher=self.teacher
        )
        other_assignment = Assignment.objects.create(
            teaching_assignment=other_teaching, title="Closed task", description="Yopiq",
            due_at=timezone.now() + timedelta(days=2), created_by=self.teacher,
            attachment=SimpleUploadedFile("task.pdf", b"private task", content_type="application/pdf"),
        )
        self.client.force_login(self.student)
        response = self.client.get(reverse("assignments:attachment", args=[other_assignment.pk]))
        self.assertEqual(response.status_code, 404)

    @override_settings(MEDIA_ROOT="/tmp/edutrack-submission-test-media")
    def test_student_can_download_own_submission_but_not_anothers(self):
        own_submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Javob",
            attachment=SimpleUploadedFile("answer.pdf", b"own answer", content_type="application/pdf"),
        )
        self.client.force_login(self.student)
        response = self.client.get(reverse("assignments:submission_attachment", args=[own_submission.pk]))
        self.assertEqual(response.status_code, 423)
        own_submission.scan_status = "CLEAN"
        own_submission.save(update_fields=["scan_status"])
        response = self.client.get(reverse("assignments:submission_attachment", args=[own_submission.pk]))
        self.assertEqual(response.status_code, 200)
        response.close()

        other_submission = Submission.objects.create(
            assignment=self.assignment, student=self.other_student, answer_text="Boshqa javob",
            attachment=SimpleUploadedFile("other.pdf", b"other answer", content_type="application/pdf"),
        )
        response = self.client.get(reverse("assignments:submission_attachment", args=[other_submission.pk]))
        self.assertEqual(response.status_code, 404)
