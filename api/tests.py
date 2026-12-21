from datetime import timedelta, time
from decimal import Decimal
import json
import re
import io
import zipfile
from pathlib import Path
from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from tempfile import TemporaryDirectory
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, IntegrityError, transaction, connection
from django.test.utils import CaptureQueriesContext
from unittest.mock import patch
from django.utils import timezone
from accounts.models import AuthRateLimit, User
from api.models import AuditEvent, OperationalAlert
from academics.models import (
    Announcement, AttendanceRecord, GroupMembership, Material, ScheduleEntry, StudyGroup, Subject,
    TeachingAssignment, UserNotification,
)
from assignments.models import Assignment, Submission
from config.production import production_configuration_errors
from config.malware_scanning import ScanResult, scan_model_file, scan_stream
from config.upload_validation import ensure_upload
from config.structured_logging import JSONFormatter


class MalwareScanningTests(SimpleTestCase):
    class FakeClamSocket:
        def __init__(self, reply):
            self.reply = reply
            self.sent = []

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def settimeout(self, timeout):
            self.timeout = timeout

        def sendall(self, payload):
            self.sent.append(payload)

        def recv(self, size):
            reply, self.reply = self.reply, b""
            return reply

    @override_settings(CLAMAV_ENABLED=False)
    def test_disabled_scanner_never_marks_a_file_clean(self):
        result = scan_stream(io.BytesIO(b"sample"))
        self.assertEqual(result.status, "ERROR")

    @override_settings(CLAMAV_ENABLED=True, CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=2, CLAMAV_CHUNK_SIZE=4)
    def test_clamav_ok_marks_stream_clean_and_uses_instream_framing(self):
        fake = self.FakeClamSocket(b"stream: OK\0")
        with patch("config.malware_scanning.socket.create_connection", return_value=fake):
            result = scan_stream(io.BytesIO(b"abcdefgh"))
        self.assertEqual(result.status, "CLEAN")
        self.assertEqual(fake.sent[0], b"zINSTREAM\0")
        self.assertEqual(fake.sent[1], b"\x00\x00\x00\x04")
        self.assertEqual(fake.sent[2], b"abcd")
        self.assertEqual(fake.sent[-1], b"\x00\x00\x00\x00")

    @override_settings(CLAMAV_ENABLED=True, CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=2)
    def test_clamav_found_result_is_quarantined(self):
        fake = self.FakeClamSocket(b"stream: Eicar-Test-Signature FOUND\0")
        with patch("config.malware_scanning.socket.create_connection", return_value=fake):
            result = scan_stream(io.BytesIO(b"sample"))
        self.assertEqual(result.status, "INFECTED")

    @override_settings(CLAMAV_ENABLED=True, CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=2)
    def test_scanner_connection_failure_is_not_clean(self):
        with patch("config.malware_scanning.socket.create_connection", side_effect=OSError("offline")):
            result = scan_stream(io.BytesIO(b"sample"))
        self.assertEqual(result.status, "ERROR")

    @override_settings(CLAMAV_ENABLED=True, CLAMAV_HOST="clamav", CLAMAV_PORT=3310, CLAMAV_TIMEOUT=2, FILE_SCAN_MAX_SIZE=3)
    def test_oversized_scan_stream_fails_closed(self):
        fake = self.FakeClamSocket(b"")
        with patch("config.malware_scanning.socket.create_connection", return_value=fake):
            result = scan_stream(io.BytesIO(b"four"))
        self.assertEqual(result.status, "ERROR")

    @override_settings(CLAMAV_ENABLED=False)
    def test_pending_scan_command_refuses_to_run_without_scanner(self):
        with self.assertRaises(CommandError):
            call_command("scan_pending_uploads")

    def test_concurrent_attachment_replacement_cannot_be_marked_clean_by_old_scan(self):
        class FakeField:
            name = "uploads/old.txt"

            def open(self, mode):
                return io.BytesIO(b"old attachment")

        class FirstQuery:
            def first(self):
                return type("Row", (), {"attachment": FakeField()})()

        class UpdateQuery:
            def update(self, **values):
                # Simulate another request replacing the attachment during scan.
                return 0

        class Manager:
            def filter(self, **conditions):
                return FirstQuery() if set(conditions) == {"pk"} else UpdateQuery()

        class FakeModel:
            _base_manager = Manager()

        with patch("config.malware_scanning.scan_stream", return_value=ScanResult("CLEAN", "ClamAV", "OK")):
            result = scan_model_file(FakeModel, 7, "attachment")
        self.assertEqual(result.status, "PENDING")
        self.assertIn("o‘zgardi", result.detail)


class ApiAuthenticationTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.student = User.objects.create_user(
            username="api-student", password="StrongPassword2026!", role=User.Role.STUDENT,
            first_name="Ali", last_name="Valiyev",
        )
        self.teacher = User.objects.create_user(
            username="api-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
            first_name="Malika", last_name="Karimova",
        )
        self.group = StudyGroup.objects.create(name="API Group", code="API-01")
        self.subject = Subject.objects.create(name="API Informatics", code="API-INFO")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        GroupMembership.objects.create(group=self.group, student=self.student)
        self.assignment = Assignment.objects.create(
            teaching_assignment=self.teaching,
            title="API test task",
            description="Test submission flow",
            due_at=timezone.now() + timedelta(days=2),
            max_score=100,
            created_by=self.teacher,
            is_published=True,
        )

    def csrf_headers(self):
        response = self.client.get("/api/v1/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        token = response.json()["data"]["csrf"]
        return {"HTTP_X_CSRFTOKEN": token}

    def test_login_is_rate_limited_after_repeated_failures(self):
        headers = self.csrf_headers()
        with patch("api.views.authenticate", return_value=None) as authenticate_mock:
            for _ in range(8):
                response = self.client.post(
                    "/api/v1/auth/login/",
                    data='{"username":"api-student","password":"wrong-password"}',
                    content_type="application/json",
                    REMOTE_ADDR="203.0.113.10",
                    **headers,
                )
                self.assertEqual(response.status_code, 400)
            blocked = self.client.post(
                "/api/v1/auth/login/",
                data='{"username":"api-student","password":"wrong-password"}',
                content_type="application/json",
                REMOTE_ADDR="203.0.113.10",
                **headers,
            )
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked["Retry-After"]), 0)
        self.assertEqual(authenticate_mock.call_count, 8)
        self.assertEqual(AuthRateLimit.objects.count(), 2)

    def test_successful_login_clears_identity_throttle_bucket(self):
        headers = self.csrf_headers()
        self.student.backend = "django.contrib.auth.backends.ModelBackend"
        with patch("api.views.authenticate", side_effect=[None, self.student]):
            failed = self.client.post(
                "/api/v1/auth/login/",
                data='{"username":"api-student","password":"wrong-password"}',
                content_type="application/json", REMOTE_ADDR="203.0.113.11", **headers,
            )
            success = self.client.post(
                "/api/v1/auth/login/",
                data='{"username":"api-student","password":"StrongPassword2026!"}',
                content_type="application/json", REMOTE_ADDR="203.0.113.11", **headers,
            )
        self.assertEqual(failed.status_code, 400)
        self.assertEqual(success.status_code, 200)
        self.assertEqual(AuthRateLimit.objects.count(), 1)  # IP bucket remains; identity bucket resets.

    def test_student_contact_details_are_not_exposed_in_teacher_workflows(self):
        self.student.email = "private-student@example.test"
        self.student.phone = "+998901234567"
        self.student.save(update_fields=["email", "phone"])
        Submission.objects.create(assignment=self.assignment, student=self.student, answer_text="Work")
        self.client.force_login(self.teacher)
        submissions = self.client.get("/api/v1/teacher/submissions/")
        self.assertEqual(submissions.status_code, 200)
        student_payload = submissions.json()["data"][0]["student"]
        self.assertEqual(student_payload["full_name"], self.student.display_name)
        self.assertNotIn("email", student_payload)
        self.assertNotIn("phone", student_payload)

        attendance = self.client.get("/api/v1/attendance/")
        self.assertEqual(attendance.status_code, 200)
        listed_student = attendance.json()["data"]["teachings"][0]["students"][0]
        self.assertNotIn("email", listed_student)
        self.assertNotIn("phone", listed_student)

    def test_password_reset_requests_are_rate_limited_without_enumeration(self):
        headers = self.csrf_headers()
        responses = []
        for _ in range(4):
            responses.append(self.client.post(
                "/api/v1/auth/password-reset/",
                data='{"email":"unknown-address@example.test"}',
                content_type="application/json", REMOTE_ADDR="203.0.113.12", **headers,
            ))
        self.assertTrue(all(response.status_code == 200 for response in responses))
        payloads = [response.json() for response in responses]
        self.assertTrue(all(item == payloads[0] for item in payloads))

    def test_public_registration_is_rate_limited(self):
        headers = self.csrf_headers()
        for _ in range(5):
            response = self.client.post(
                "/api/v1/auth/register/",
                data=json.dumps({"username": "spam-signup", "email": "spam@example.test"}),
                content_type="application/json", REMOTE_ADDR="203.0.113.13", **headers,
            )
            self.assertEqual(response.status_code, 400)
        blocked = self.client.post(
            "/api/v1/auth/register/",
            data=json.dumps({"username": "spam-signup", "email": "spam@example.test"}),
            content_type="application/json", REMOTE_ADDR="203.0.113.13", **headers,
        )
        self.assertEqual(blocked.status_code, 429)

    def test_me_returns_unauthenticated_state(self):
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["data"]["authenticated"])

    def test_api_responses_are_not_cached_and_vary_by_cookie(self):
        response = self.client.get("/api/v1/auth/me/")
        self.assertIn("no-store", response.get("Cache-Control", ""))
        self.assertIn("private", response.get("Cache-Control", ""))
        self.assertIn("Cookie", response.get("Vary", ""))

    def test_student_can_login_and_submit_assignment(self):
        headers = self.csrf_headers()
        response = self.client.post(
            "/api/v1/auth/login/",
            data='{"username":"api-student","password":"StrongPassword2026!"}',
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 200)
        headers = self.csrf_headers()  # Django rotates the token after login.
        response = self.client.post(
            f"/api/v1/assignments/{self.assignment.pk}/submit/",
            data='{"answer_text":"My API answer"}',
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Submission.objects.filter(assignment=self.assignment, student=self.student).exists())

    def test_student_cannot_open_teacher_submissions_endpoint(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/teacher/submissions/")
        self.assertEqual(response.status_code, 403)

    def test_teacher_can_grade_only_own_assignment_submission(self):
        submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Work",
        )
        self.client.force_login(self.teacher)
        headers = self.csrf_headers()
        response = self.client.post(
            f"/api/v1/submissions/{submission.pk}/grade/",
            data='{"score":"88","feedback":"Yaxshi"}',
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 200)
        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.GRADED)
        self.assertEqual(float(submission.score), 88.0)

    def test_json_array_payload_returns_validation_error_not_server_error(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            "/api/v1/announcements/",
            data='["not", "an", "object"]',
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Announcement.objects.exists())

    def test_announcement_rejects_title_longer_than_model_limit(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            "/api/v1/announcements/",
            data=json.dumps({"title": "A" * 181, "body": "Announcement body", "group": self.group.pk}),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Announcement.objects.exists())

    def test_admin_subject_rejects_invalid_color_format(self):
        admin = User.objects.create_user(
            username="subject-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.client.force_login(admin)
        response = self.client.post(
            "/api/v1/admin/subjects/create/",
            data=json.dumps({"name": "Invalid Color Subject", "code": "BADCLR", "color": "blue"}),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Subject.objects.filter(code="BADCLR").exists())

    def test_grade_rejects_nan_without_server_error(self):
        submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Work",
        )
        self.client.force_login(self.teacher)
        response = self.client.post(
            f"/api/v1/submissions/{submission.pk}/grade/",
            data='{"score":"NaN","feedback":"Invalid score"}',
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        submission.refresh_from_db()
        self.assertEqual(submission.status, Submission.Status.SUBMITTED)
        self.assertIsNone(submission.score)

    def test_grade_supports_maximum_10000_with_two_decimal_places(self):
        self.assignment.max_score = 10000
        self.assignment.save(update_fields=["max_score"])
        submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Perfect work",
        )
        self.client.force_login(self.teacher)
        response = self.client.post(
            f"/api/v1/submissions/{submission.pk}/grade/",
            data='{"score":"10000.00","feedback":"Excellent"}',
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        submission.refresh_from_db()
        self.assertEqual(str(submission.score), "10000.00")

    def test_grade_rejects_more_than_two_decimal_places(self):
        submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Work",
        )
        self.client.force_login(self.teacher)
        response = self.client.post(
            f"/api/v1/submissions/{submission.pk}/grade/",
            data='{"score":"88.123"}',
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)

    def test_student_grade_csv_is_not_cached(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/reports/export/?kind=grades")
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_admin_schedule_rejects_room_time_conflicts(self):
        second_teacher = User.objects.create_user(
            username="room-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
        )
        second_group = StudyGroup.objects.create(name="Second Room Group", code="ROOM-02")
        second_subject = Subject.objects.create(name="Second Room Subject", code="ROOM-SUB")
        second_teaching = TeachingAssignment.objects.create(
            group=second_group, subject=second_subject, teacher=second_teacher,
        )
        ScheduleEntry.objects.create(
            teaching_assignment=self.teaching, weekday=2, start_time=time(9, 0),
            end_time=time(10, 0), room="Lab-1",
        )
        admin = User.objects.create_user(
            username="room-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.client.force_login(admin)
        response = self.client.post(
            "/api/v1/admin/schedule/create/",
            data=json.dumps({
                "teaching_assignment": second_teaching.pk, "weekday": 2,
                "start_time": "09:30", "end_time": "10:30", "room": "lab-1",
            }),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(ScheduleEntry.objects.filter(teaching_assignment=second_teaching).exists())

    def test_admin_schedule_rejects_group_or_teacher_time_conflicts(self):
        admin = User.objects.create_user(
            username="api-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        ScheduleEntry.objects.create(
            teaching_assignment=self.teaching,
            weekday=0,
            start_time=time(9, 0),
            end_time=time(10, 0),
            room="101",
        )
        self.client.force_login(admin)
        headers = self.csrf_headers()
        response = self.client.post(
            "/api/v1/admin/schedule/create/",
            data=json.dumps({
                "teaching_assignment": self.teaching.pk,
                "weekday": 0,
                "start_time": "09:30",
                "end_time": "10:30",
                "room": "102",
            }),
            content_type="application/json",
            **headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("dars", response.json()["message"].lower())

    def test_teacher_can_mark_attendance_for_own_group(self):
        self.client.force_login(self.teacher)
        response = self.client.post(
            "/api/v1/attendance/",
            data=json.dumps({
                "teaching_assignment": self.teaching.pk,
                "date": timezone.localdate().isoformat(),
                "records": [{"student_id": self.student.pk, "status": "ABSENT", "note": "Sababsiz"}],
            }),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        record = AttendanceRecord.objects.get(student=self.student, teaching_assignment=self.teaching)
        self.assertEqual(record.status, AttendanceRecord.Status.ABSENT)
        self.assertTrue(UserNotification.objects.filter(recipient=self.student, kind=UserNotification.Kind.ATTENDANCE).exists())

    def test_teacher_cannot_mark_another_teachers_group(self):
        other_teacher = User.objects.create_user(
            username="other-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
        )
        self.client.force_login(other_teacher)
        response = self.client.post(
            "/api/v1/attendance/",
            data=json.dumps({
                "teaching_assignment": self.teaching.pk,
                "date": timezone.localdate().isoformat(),
                "records": [{"student_id": self.student.pk, "status": "PRESENT"}],
            }),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 403)

    def test_student_cannot_mark_attendance_and_only_sees_own_history(self):
        AttendanceRecord.objects.create(
            teaching_assignment=self.teaching, student=self.student,
            date=timezone.localdate(), status=AttendanceRecord.Status.PRESENT,
            marked_by=self.teacher,
        )
        self.client.force_login(self.student)
        get_response = self.client.get("/api/v1/attendance/")
        self.assertEqual(get_response.status_code, 200)
        self.assertEqual(len(get_response.json()["data"]["items"]), 1)
        post_response = self.client.post(
            "/api/v1/attendance/",
            data=json.dumps({"teaching_assignment": self.teaching.pk, "date": timezone.localdate().isoformat(), "records": []}),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(post_response.status_code, 403)

    def test_admin_can_update_user_and_cannot_remove_last_active_admin(self):
        admin = User.objects.create_user(
            username="api-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.client.force_login(admin)
        response = self.client.patch(
            f"/api/v1/admin/users/{self.student.pk}/update/",
            data=json.dumps({"first_name": "Updated", "is_active": False}),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "Updated")
        self.assertFalse(self.student.is_active)

        response = self.client.patch(
            f"/api/v1/admin/users/{admin.pk}/update/",
            data=json.dumps({"is_active": False}),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)

    def test_admin_cannot_change_role_when_user_has_academic_records(self):
        admin = User.objects.create_user(
            username="role-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.client.force_login(admin)
        response = self.client.patch(
            f"/api/v1/admin/users/{self.student.pk}/update/",
            data=json.dumps({"role": User.Role.TEACHER}),
            content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.student.refresh_from_db()
        self.assertEqual(self.student.role, User.Role.STUDENT)

    def test_notifications_are_private_and_can_be_marked_read(self):
        notification = UserNotification.objects.create(
            recipient=self.student, actor=self.teacher,
            kind=UserNotification.Kind.SYSTEM, title="Test xabar",
        )
        self.client.force_login(self.teacher)
        forbidden = self.client.post(
            f"/api/v1/notifications/{notification.pk}/read/", data="{}",
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(forbidden.status_code, 404)
        self.client.force_login(self.student)
        allowed = self.client.post(
            f"/api/v1/notifications/{notification.pk}/read/", data="{}",
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(allowed.status_code, 200)
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_report_export_respects_student_scope(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/reports/export/?kind=grades")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        forbidden = self.client.get("/api/v1/reports/export/?kind=users")
        self.assertEqual(forbidden.status_code, 403)


class PhaseSixApiTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.student = User.objects.create_user(
            username="phase6-student", password="StrongPassword2026!",
            email="phase6-student@example.test", role=User.Role.STUDENT,
            first_name="Aziza", last_name="Test",
        )
        self.teacher = User.objects.create_user(
            username="phase6-teacher", password="StrongPassword2026!",
            role=User.Role.TEACHER, first_name="Teacher", last_name="Test",
        )
        self.admin = User.objects.create_user(
            username="phase6-admin", password="StrongPassword2026!",
            role=User.Role.ADMIN,
        )
        self.group = StudyGroup.objects.create(name="Phase Six Group", code="P6-01")
        self.subject = Subject.objects.create(name="Phase Six Math", code="P6-MATH")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        GroupMembership.objects.create(group=self.group, student=self.student)
        self.assignment = Assignment.objects.create(
            teaching_assignment=self.teaching, title="Phase Six Assignment",
            description="Testing report output", due_at=timezone.now() + timedelta(days=2),
            max_score=100, created_by=self.teacher, is_published=True,
        )
        self.submission = Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Completed",
            status=Submission.Status.GRADED, score=88,
        )
        AttendanceRecord.objects.create(
            teaching_assignment=self.teaching, student=self.student,
            date=timezone.localdate(), status=AttendanceRecord.Status.PRESENT,
            marked_by=self.teacher,
        )

    def csrf_headers(self, client=None):
        client = client or self.client
        response = client.get("/api/v1/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        return {"HTTP_X_CSRFTOKEN": response.json()["data"]["csrf"]}

    def client_for(self, user):
        """Use an independent session per role to avoid test-session leakage."""
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        me = client.get("/api/v1/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertTrue(me.json()["data"]["authenticated"])
        self.assertEqual(me.json()["data"]["user"]["role"], user.role)
        return client

    def test_profile_is_private_and_can_be_updated(self):
        self.client.force_login(self.student)
        response = self.client.patch(
            "/api/v1/profile/",
            data=json.dumps({"first_name": "Aziza Updated", "phone": "+998901234567"}),
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, "Aziza Updated")
        self.assertEqual(self.student.phone, "+998901234567")

    def test_change_password_requires_current_password_and_preserves_session(self):
        self.client.force_login(self.student)
        response = self.client.post(
            "/api/v1/profile/password/",
            data=json.dumps({
                "current_password": "StrongPassword2026!",
                "new_password": "NewSecurePassword2026!",
                "password_confirm": "NewSecurePassword2026!",
            }),
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.student.__class__.objects.get(pk=self.student.pk).check_password("NewSecurePassword2026!"))
        me = self.client.get("/api/v1/auth/me/")
        self.assertTrue(me.json()["data"]["authenticated"])

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", FRONTEND_BASE_URL="http://testserver")
    def test_password_reset_email_and_confirmation(self):
        response = self.client.post(
            "/api/v1/auth/password-reset/",
            data=json.dumps({"email": self.student.email}),
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r"#/reset-password/([^/]+)/([^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(link)
        uid, token = link.groups()
        response = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            data=json.dumps({
                "uid": uid, "token": token,
                "new_password": "ResetSecurePassword2026!",
                "password_confirm": "ResetSecurePassword2026!",
            }),
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password("ResetSecurePassword2026!"))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_request_does_not_disclose_unknown_email(self):
        response = self.client.post(
            "/api/v1/auth/password-reset/",
            data=json.dumps({"email": "unknown@example.test"}),
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn("Agar", response.json()["data"]["message"])

    def test_admin_analytics_is_admin_only(self):
        self.client.force_login(self.teacher)
        denied = self.client.get("/api/v1/analytics/")
        self.assertEqual(denied.status_code, 403)
        self.client.force_login(self.admin)
        allowed = self.client.get("/api/v1/analytics/")
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.json()["data"]["totals"]["students"], 1)
        self.assertEqual(len(allowed.json()["data"]["monthly"]), 6)
        self.assertEqual(allowed.json()["data"]["average_grade_percent"], 88.0)
        current_month = timezone.localdate().strftime("%Y-%m")
        current_metrics = next(item for item in allowed.json()["data"]["monthly"] if item["month"] == current_month)
        self.assertEqual(current_metrics["attendance"], 1)
        self.assertEqual(current_metrics["graded_submissions"], 1)
        self.assertEqual(current_metrics["new_users"], 3)

    def test_admin_analytics_aggregates_grade_buckets_in_database(self):
        scores = (35, 60, 75)
        for index, score in enumerate(scores, start=1):
            student = User.objects.create_user(
                username=f"analytics-student-{index}", password="StrongPassword2026!",
                role=User.Role.STUDENT,
            )
            GroupMembership.objects.create(group=self.group, student=student)
            Submission.objects.create(
                assignment=self.assignment, student=student, answer_text="Done",
                status=Submission.Status.GRADED, score=score,
            )
        self.client.force_login(self.admin)
        response = self.client.get("/api/v1/analytics/")
        self.assertEqual(response.status_code, 200)
        data = response.json()["data"]
        self.assertEqual(data["average_grade_percent"], 64.5)
        self.assertEqual([item["total"] for item in data["grade_distribution"]], [1, 1, 1, 1])

    def test_pdf_attendance_and_grades_exports_are_scoped(self):
        self.client.force_login(self.student)
        for kind in ("attendance", "grades"):
            response = self.client.get(f"/api/v1/reports/pdf/?kind={kind}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertTrue(response.content.startswith(b"%PDF"))
        denied = self.client.get("/api/v1/reports/pdf/?kind=overview")
        self.assertEqual(denied.status_code, 403)

    def test_pdf_overview_is_available_to_admin(self):
        self.client.force_login(self.admin)
        response = self.client.get("/api/v1/reports/pdf/?kind=overview")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF"))


class PhaseSevenOperationalTests(TestCase):
    def test_health_endpoint_checks_database_and_is_cache_disabled(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"], {"status": "ok", "database": "ok"})
        self.assertIn("no-store", response["Cache-Control"])

    @patch("api.views.connection.cursor", side_effect=DatabaseError("private connection detail"))
    def test_health_endpoint_hides_database_errors(self, _database_cursor):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private connection detail", response.content.decode("utf-8"))

    def test_registration_rejects_non_object_json_without_server_error(self):
        response = self.client.post(
            "/api/v1/auth/register/", data='["not", "an", "object"]',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        User.objects.create_user(
            username="existing-email", password="StrongPassword2026!",
            email="student@example.test", role=User.Role.STUDENT,
        )
        response = self.client.post(
            "/api/v1/auth/register/",
            data=json.dumps({
                "username": "another-user", "first_name": "New", "last_name": "Student",
                "email": "STUDENT@example.test", "password": "OtherStrongPassword2026!",
                "password_confirm": "OtherStrongPassword2026!",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="another-user").exists())

    def test_registration_creates_a_valid_student_account(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            data=json.dumps({
                "username": "new-student", "first_name": "Yangi", "last_name": "Oquvchi",
                "email": "new-student@example.test", "password": "UniqueStrongPass2026!",
                "password_confirm": "UniqueStrongPass2026!", "role": "ADMIN",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        created = User.objects.get(username="new-student")
        self.assertEqual(created.role, User.Role.STUDENT)
        self.assertFalse(created.is_staff)

    def test_admin_user_creation_rejects_duplicate_email(self):
        admin = User.objects.create_user(
            username="phase7-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        User.objects.create_user(
            username="email-owner", password="StrongPassword2026!",
            email="taken@example.test", role=User.Role.STUDENT,
        )
        self.client.force_login(admin)
        response = self.client.post(
            "/api/v1/admin/users/create/",
            data=json.dumps({
                "username": "email-duplicate", "first_name": "Test",
                "email": "TAKEN@example.test", "password": "OtherStrongPass2026!",
                "role": "TEACHER",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username="email-duplicate").exists())


class PhaseEightCoverageTests(TestCase):
    """Regression coverage for the student/teacher flows most visible in the UI."""

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.student = User.objects.create_user(
            username="phase8-student", password="StrongPassword2026!",
            role=User.Role.STUDENT, first_name="Ali", last_name="Test",
        )
        self.other_student = User.objects.create_user(
            username="phase8-other", password="StrongPassword2026!",
            role=User.Role.STUDENT, first_name="Vali", last_name="Other",
        )
        self.teacher = User.objects.create_user(
            username="phase8-teacher", password="StrongPassword2026!",
            role=User.Role.TEACHER, first_name="Malika", last_name="Teacher",
        )
        self.admin = User.objects.create_user(
            username="phase8-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.other_teacher = User.objects.create_user(
            username="phase8-other-teacher", password="StrongPassword2026!",
            role=User.Role.TEACHER, first_name="Sardor", last_name="Other",
        )
        self.group = StudyGroup.objects.create(name="Phase Eight Group", code="P8-01")
        self.other_group = StudyGroup.objects.create(name="Phase Eight Other", code="P8-02")
        self.subject = Subject.objects.create(name="Phase Eight Informatics", code="P8-INFO")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        # The second group belongs to a different teacher. This makes the
        # authorization tests genuinely exercise an unassigned group.
        self.other_teaching = TeachingAssignment.objects.create(
            group=self.other_group, subject=self.subject, teacher=self.other_teacher,
        )
        # Guard the fixture itself: the permission tests must target a group
        # that is genuinely not assigned to the authenticated teacher.
        self.assertNotEqual(self.other_teaching.teacher_id, self.teacher.pk)
        self.assertFalse(TeachingAssignment.objects.filter(
            teacher_id=self.teacher.pk, group_id=self.other_group.pk,
        ).exists())
        GroupMembership.objects.create(group=self.group, student=self.student)

    def csrf_headers(self, client=None):
        client = client or self.client
        response = client.get("/api/v1/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        return {"HTTP_X_CSRFTOKEN": response.json()["data"]["csrf"]}

    def client_for(self, user):
        """Use an independent session per role to avoid test-session leakage."""
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        me = client.get("/api/v1/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertTrue(me.json()["data"]["authenticated"])
        self.assertEqual(me.json()["data"]["user"]["role"], user.role)
        return client

    def test_student_attendance_history_supports_pagination(self):
        from datetime import date

        for offset in range(3):
            AttendanceRecord.objects.create(
                teaching_assignment=self.teaching, student=self.student,
                date=date(2026, 12, 1 + offset), status=AttendanceRecord.Status.PRESENT,
                marked_by=self.teacher,
            )
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/attendance/?page=1&page_size=2")
        payload = response.json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["pagination"]["count"], 3)
        self.assertEqual(len(payload["items"]), 2)
        self.assertEqual(payload["items"][0]["date"], "2026-12-03")

    def test_teacher_can_upload_material_and_group_student_can_download_it(self):
        # Separate clients model separate browser sessions and avoid changing
        # the authenticated principal while a streamed file is still open.
        teacher_client = self.client_for(self.teacher)
        student_client = self.client_for(self.student)
        with TemporaryDirectory(prefix="edutrack-p8-media-") as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = teacher_client.post(
                    "/api/v1/materials/",
                    data={
                        "teaching_assignment": str(self.teaching.pk),
                        "title": "Konspekt",
                        "description": "Dars materiali",
                        "file": SimpleUploadedFile("lesson.pdf", b"%PDF-1.4 demo", content_type="application/pdf"),
                    },
                    **self.csrf_headers(teacher_client),
                )
                self.assertEqual(response.status_code, 201, response.content.decode())
                self.assertEqual(response.json()["data"]["scan_status"], "PENDING")
                material = Material.objects.get(pk=response.json()["data"]["id"])

                listed = student_client.get("/api/v1/materials/")
                self.assertEqual(listed.status_code, 200)
                self.assertEqual([item["id"] for item in listed.json()["data"]], [material.pk])
                self.assertIsNone(listed.json()["data"][0]["download_url"])
                download = student_client.get(f"/academics/materials/{material.pk}/download/")
                self.assertEqual(download.status_code, 423)
                material.scan_status = "CLEAN"
                material.save(update_fields=["scan_status"])
                listed = student_client.get("/api/v1/materials/")
                self.assertTrue(listed.json()["data"][0]["download_url"])
                download = student_client.get(f"/academics/materials/{material.pk}/download/")
                self.assertEqual(download.status_code, 200)
                self.assertIn("attachment", download["Content-Disposition"])
                try:
                    # FileResponse is streaming; consume its iterator instead
                    # of reading the non-existent HttpResponse.content field.
                    downloaded_bytes = b"".join(download.streaming_content)
                    self.assertEqual(downloaded_bytes, b"%PDF-1.4 demo")
                finally:
                    download.close()

    def test_student_cannot_upload_material_and_teacher_cannot_upload_to_unassigned_group(self):
        student_client = self.client_for(self.student)
        denied_student = student_client.post(
            "/api/v1/materials/",
            data={
                "teaching_assignment": self.teaching.pk,
                "title": "No",
                "file": SimpleUploadedFile("student.pdf", b"%PDF-1.4 demo", content_type="application/pdf"),
            },
            **self.csrf_headers(student_client),
        )
        self.assertEqual(denied_student.status_code, 403, denied_student.content.decode())

        teacher_client = self.client_for(self.teacher)
        self.assertNotEqual(self.other_teaching.teacher_id, self.teacher.pk)
        self.assertFalse(TeachingAssignment.objects.filter(
            teacher_id=self.teacher.pk, group_id=self.other_group.pk,
        ).exists())
        denied_group = teacher_client.post(
            "/api/v1/materials/",
            data={
                "teaching_assignment": self.other_teaching.pk,
                "title": "No",
                "file": SimpleUploadedFile("other-group.pdf", b"%PDF-1.4 demo", content_type="application/pdf"),
            },
            **self.csrf_headers(teacher_client),
        )
        self.assertEqual(denied_group.status_code, 403, denied_group.content.decode())
        self.assertFalse(Material.objects.exists())

    def test_teacher_can_upload_zip_material_allowed_by_api(self):
        archive_data = io.BytesIO()
        with zipfile.ZipFile(archive_data, "w") as archive:
            archive.writestr("lesson.txt", "EduTrack dars materiali")
        with TemporaryDirectory(prefix="edutrack-p8-zip-") as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.client.force_login(self.teacher)
                response = self.client.post(
                    "/api/v1/materials/",
                    data={
                        "teaching_assignment": str(self.teaching.pk),
                        "title": "Arxiv material",
                        "file": SimpleUploadedFile("materials.zip", archive_data.getvalue(), content_type="application/zip"),
                    },
                    **self.csrf_headers(),
                )
                self.assertEqual(response.status_code, 201, response.content.decode())

    def test_teacher_announcement_is_group_scoped_and_notifies_only_members(self):
        teacher_client = self.client_for(self.teacher)
        response = teacher_client.post(
            "/api/v1/announcements/",
            data=json.dumps({"title": "Nazorat ishi", "body": "Juma kuni nazorat ishi bo‘ladi.", "group": self.group.pk}),
            content_type="application/json", **self.csrf_headers(teacher_client),
        )
        self.assertEqual(response.status_code, 201, response.content.decode())
        announcement = Announcement.objects.get(pk=response.json()["data"]["id"])
        self.assertTrue(UserNotification.objects.filter(
            recipient=self.student, kind=UserNotification.Kind.ANNOUNCEMENT,
        ).exists())
        self.assertFalse(UserNotification.objects.filter(
            recipient=self.other_student, kind=UserNotification.Kind.ANNOUNCEMENT,
        ).exists())

        student_client = self.client_for(self.student)
        visible = student_client.get("/api/v1/announcements/")
        self.assertEqual(visible.status_code, 200)
        self.assertIn(announcement.pk, [item["id"] for item in visible.json()["data"]])

        other_student_client = self.client_for(self.other_student)
        hidden = other_student_client.get("/api/v1/announcements/")
        self.assertEqual(hidden.status_code, 200)
        self.assertNotIn(announcement.pk, [item["id"] for item in hidden.json()["data"]])

    def test_teacher_cannot_publish_announcement_to_unassigned_group(self):
        teacher_client = self.client_for(self.teacher)
        self.assertNotEqual(self.other_teaching.teacher_id, self.teacher.pk)
        self.assertFalse(TeachingAssignment.objects.filter(
            teacher_id=self.teacher.pk, group_id=self.other_group.pk,
        ).exists())
        response = teacher_client.post(
            "/api/v1/announcements/",
            data=json.dumps({"title": "Ruxsatsiz", "body": "Matn", "group": self.other_group.pk}),
            content_type="application/json", **self.csrf_headers(teacher_client),
        )
        self.assertEqual(response.status_code, 403, response.content.decode())
        self.assertFalse(Announcement.objects.exists())

    def test_student_schedule_only_contains_own_group_lessons(self):
        from datetime import time
        ScheduleEntry.objects.create(
            teaching_assignment=self.teaching, weekday=0,
            start_time=time(9, 0), end_time=time(10, 0), room="101",
        )
        ScheduleEntry.objects.create(
            teaching_assignment=self.other_teaching, weekday=1,
            start_time=time(10, 0), end_time=time(11, 0), room="102",
        )
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/schedule/")
        self.assertEqual(response.status_code, 200)
        rows = response.json()["data"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["teaching"]["group"]["id"], self.group.pk)

    def test_pdf_export_has_attachment_and_private_cache_headers(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/reports/pdf/?kind=attendance")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_attendance_rejects_future_dates_without_creating_records(self):
        from datetime import timedelta
        future = (timezone.localdate() + timedelta(days=1)).isoformat()
        self.client.force_login(self.teacher)
        response = self.client.post(
            "/api/v1/attendance/",
            data=json.dumps({
                "teaching_assignment": self.teaching.pk,
                "date": future,
                "records": [{"student_id": self.student.pk, "status": "PRESENT"}],
            }),
            content_type="application/json", **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(AttendanceRecord.objects.exists())

    def test_notification_read_all_only_updates_current_users_notifications(self):
        mine = UserNotification.objects.create(
            recipient=self.student, actor=self.teacher,
            kind=UserNotification.Kind.SYSTEM, title="Mening xabarim",
        )
        theirs = UserNotification.objects.create(
            recipient=self.other_student, actor=self.teacher,
            kind=UserNotification.Kind.SYSTEM, title="Boshqa xabar",
        )
        self.client.force_login(self.student)
        response = self.client.post(
            "/api/v1/notifications/read-all/", data="{}", content_type="application/json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        mine.refresh_from_db()
        theirs.refresh_from_db()
        self.assertIsNotNone(mine.read_at)
        self.assertIsNone(theirs.read_at)


class ProductionConfigurationTests(SimpleTestCase):
    def valid_config(self):
        return {
            "SECRET_KEY": "a" * 64,
            "DEBUG": False,
            "DB_ENGINE": "postgresql",
            "DB_NAME": "edutrack_ci",
            "DB_USER": "edutrack_ci",
            "DB_HOST": "127.0.0.1",
            "DB_SSLMODE": "prefer",
            "DB_CONNECT_TIMEOUT": 5,
            "DB_PASSWORD": "strong-database-password-2026-very-long",
            "ALLOWED_HOSTS": ["edutrack-ci.test", "127.0.0.1", "localhost"],
            "FRONTEND_BASE_URL": "https://edutrack-ci.test",
            "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "EMAIL_HOST": "smtp.edutrack-ci.test",
            "EMAIL_PORT": 587,
            "EMAIL_HOST_USER": "ci-user",
            "EMAIL_HOST_PASSWORD": "ci-smtp-password",
            "EMAIL_USE_TLS": True,
            "EMAIL_USE_SSL": False,
            "DEFAULT_FROM_EMAIL": "EduTrack <noreply@edutrack-ci.test>",
            "SECURE_SSL_REDIRECT": True,
            "SECURE_HSTS_SECONDS": 31536000,
            "SECURE_PROXY_SSL_HEADER": "HTTP_X_FORWARDED_PROTO",
            "SESSION_COOKIE_SECURE": True,
            "CSRF_COOKIE_SECURE": True,
            "CSRF_TRUSTED_ORIGINS": ["https://edutrack-ci.test"],
            "CLAMAV_ENABLED": True,
            "CLAMAV_HOST": "clamav",
            "CLAMAV_PORT": 3310,
            "CLAMAV_TIMEOUT": 3,
            "FILE_SCAN_MAX_SIZE": 10 * 1024 * 1024,
        }

    def test_valid_production_configuration_passes(self):
        self.assertEqual(production_configuration_errors(self.valid_config()), [])

    def test_rejects_placeholder_secrets_and_sqlite(self):
        config = self.valid_config()
        config["SECRET_KEY"] = "dev-only-change-this-secret-key"
        config["DB_ENGINE"] = "sqlite"
        config["DB_PASSWORD"] = "change-this-password"
        errors = production_configuration_errors(config)
        self.assertTrue(any("SECRET_KEY" in error for error in errors))
        self.assertTrue(any("DB_ENGINE" in error for error in errors))
        self.assertTrue(any("DB_PASSWORD" in error for error in errors))

    def test_rejects_wildcard_hosts_and_http_frontend(self):
        config = self.valid_config()
        config["ALLOWED_HOSTS"] = ["*"]
        config["FRONTEND_BASE_URL"] = "http://edutrack.example.com"
        errors = production_configuration_errors(config)
        self.assertTrue(any("ALLOWED_HOSTS" in error for error in errors))
        self.assertTrue(any("FRONTEND_BASE_URL" in error for error in errors))

    def test_rejects_example_domain_placeholders(self):
        config = self.valid_config()
        config["ALLOWED_HOSTS"] = ["edutrack.example.com", "127.0.0.1"]
        config["FRONTEND_BASE_URL"] = "https://edutrack.example.com"
        config["EMAIL_HOST"] = "smtp.example.com"
        config["DEFAULT_FROM_EMAIL"] = "EduTrack <noreply@example.com>"
        errors = production_configuration_errors(config)
        self.assertGreaterEqual(len(errors), 4)

    def test_rejects_placeholder_csrf_trusted_origin(self):
        config = self.valid_config()
        config["CSRF_TRUSTED_ORIGINS"] = ["https://edutrack.example.com"]
        errors = production_configuration_errors(config)
        self.assertTrue(any("CSRF_TRUSTED_ORIGINS" in error for error in errors))

    def test_rejects_localhost_frontend_and_smtp(self):
        config = self.valid_config()
        config["FRONTEND_BASE_URL"] = "https://localhost"
        config["EMAIL_HOST"] = "localhost"
        errors = production_configuration_errors(config)
        self.assertTrue(any("FRONTEND_BASE_URL" in error for error in errors))
        self.assertTrue(any("EMAIL_HOST" in error for error in errors))

    def test_rejects_console_email_backend(self):
        config = self.valid_config()
        config["EMAIL_BACKEND"] = "django.core.mail.backends.console.EmailBackend"
        errors = production_configuration_errors(config)
        self.assertTrue(any("EMAIL_BACKEND" in error for error in errors))

    def test_rejects_insecure_transport_and_short_hsts(self):
        config = self.valid_config()
        config["SECURE_SSL_REDIRECT"] = False
        config["SECURE_HSTS_SECONDS"] = 3600
        config["SECURE_PROXY_SSL_HEADER"] = ""
        errors = production_configuration_errors(config)
        self.assertTrue(any("SECURE_SSL_REDIRECT" in error for error in errors))
        self.assertTrue(any("SECURE_HSTS_SECONDS" in error for error in errors))
        self.assertTrue(any("SECURE_PROXY_SSL_HEADER" in error for error in errors))

    def test_rejects_placeholder_smtp_credentials(self):
        config = self.valid_config()
        config["EMAIL_HOST_USER"] = "replace-with-smtp-user"
        config["EMAIL_HOST_PASSWORD"] = "replace-with-smtp-password"
        errors = production_configuration_errors(config)
        self.assertTrue(any("placeholder" in error.lower() for error in errors))

    def test_rejects_invalid_smtp_port(self):
        config = self.valid_config()
        config["EMAIL_PORT"] = 70000
        errors = production_configuration_errors(config)
        self.assertTrue(any("EMAIL_PORT" in error for error in errors))

    def test_rejects_incomplete_smtp_authentication(self):
        config = self.valid_config()
        config["EMAIL_HOST_PASSWORD"] = ""
        errors = production_configuration_errors(config)
        self.assertTrue(any("EMAIL_HOST_USER" in error for error in errors))

    def test_rejects_invalid_postgresql_connection_options(self):
        config = self.valid_config()
        config["DB_SSLMODE"] = "unsafe"
        config["DB_CONNECT_TIMEOUT"] = 0
        errors = production_configuration_errors(config)
        self.assertTrue(any("DB_SSLMODE" in error for error in errors))
        self.assertTrue(any("DB_CONNECT_TIMEOUT" in error for error in errors))

    def test_rejects_missing_database_identity(self):
        config = self.valid_config()
        config["DB_HOST"] = ""
        config["DB_USER"] = ""
        errors = production_configuration_errors(config)
        self.assertTrue(any("DB_HOST" in error for error in errors))
        self.assertTrue(any("DB_USER" in error for error in errors))

    def test_rejects_csrf_origin_not_allowed_by_host(self):
        config = self.valid_config()
        config["CSRF_TRUSTED_ORIGINS"] = ["https://other-ci.test"]
        errors = production_configuration_errors(config)
        self.assertTrue(any("ALLOWED_HOSTS" in error for error in errors))

    def test_rejects_frontend_url_with_embedded_credentials(self):
        config = self.valid_config()
        config["FRONTEND_BASE_URL"] = "https://user:secret@edutrack-ci.test"
        errors = production_configuration_errors(config)
        self.assertTrue(any("login/parol" in error for error in errors))

    def test_rejects_tls_and_ssl_enabled_together(self):
        config = self.valid_config()
        config["EMAIL_USE_SSL"] = True
        errors = production_configuration_errors(config)
        self.assertTrue(any("EMAIL_USE_TLS" in error for error in errors))


    def test_production_requires_an_enabled_nonlocal_malware_scanner(self):
        config = self.valid_config()
        config["CLAMAV_ENABLED"] = False
        config["CLAMAV_HOST"] = "localhost"
        errors = production_configuration_errors(config)
        self.assertTrue(any("CLAMAV_ENABLED" in error for error in errors))
        self.assertTrue(any("CLAMAV_HOST" in error for error in errors))

    def test_rejects_invalid_clamav_port_and_timeout(self):
        config = self.valid_config()
        config["CLAMAV_PORT"] = 70000
        config["CLAMAV_TIMEOUT"] = 60
        config["FILE_SCAN_MAX_SIZE"] = 1024
        errors = production_configuration_errors(config)
        self.assertTrue(any("CLAMAV_PORT" in error for error in errors))
        self.assertTrue(any("CLAMAV_TIMEOUT" in error for error in errors))
        self.assertTrue(any("FILE_SCAN_MAX_SIZE" in error for error in errors))


class UserEmailConstraintTests(TestCase):
    def test_nonempty_email_is_case_insensitively_unique_in_database(self):
        User.objects.create_user(
            username="email-lower", password="StrongPassword2026!", email="Same@example.test"
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="email-upper", password="StrongPassword2026!", email="same@EXAMPLE.test"
                )

    def test_multiple_blank_emails_are_allowed(self):
        User.objects.create_user(username="blank-email-one", password="StrongPassword2026!", email="")
        User.objects.create_user(username="blank-email-two", password="StrongPassword2026!", email="")
        self.assertEqual(User.objects.filter(email="").count(), 2)


class UploadSignatureValidationTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="upload-student", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        self.teacher = User.objects.create_user(
            username="upload-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
        )
        self.group = StudyGroup.objects.create(name="Upload test group", code="UP-01")
        self.subject = Subject.objects.create(name="Upload test subject", code="UP-SUB")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        GroupMembership.objects.create(group=self.group, student=self.student)
        self.assignment = Assignment.objects.create(
            teaching_assignment=self.teaching, title="Existing task", description="Task",
            due_at=timezone.now() + timedelta(days=1), max_score=100, created_by=self.teacher,
        )

    def make_zip_payload(self, files):
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return output.getvalue()

    def test_rejects_pdf_extension_with_non_pdf_content(self):
        upload = SimpleUploadedFile("lesson.pdf", b"this is not a PDF", content_type="application/pdf")
        self.assertIsNotNone(ensure_upload(upload))

    def test_rejects_png_extension_with_jpeg_content(self):
        upload = SimpleUploadedFile("photo.png", b"\xff\xd8\xff\xe0fake", content_type="image/png")
        self.assertIsNotNone(ensure_upload(upload))

    def test_accepts_valid_pdf_png_and_jpeg_files(self):
        from PIL import Image

        pdf = SimpleUploadedFile("lesson.pdf", b"%PDF-1.7\nEduTrack", content_type="application/pdf")
        png_buffer = io.BytesIO()
        Image.new("RGB", (1, 1), color=(255, 255, 255)).save(png_buffer, format="PNG")
        png = SimpleUploadedFile("image.png", png_buffer.getvalue(), content_type="image/png")
        jpeg_buffer = io.BytesIO()
        Image.new("RGB", (1, 1), color=(100, 120, 140)).save(jpeg_buffer, format="JPEG")
        jpeg = SimpleUploadedFile("image.jpg", jpeg_buffer.getvalue(), content_type="image/jpeg")
        self.assertIsNone(ensure_upload(pdf))
        self.assertIsNone(ensure_upload(png))
        self.assertIsNone(ensure_upload(jpeg))

    def test_docx_requires_office_package_entries(self):
        fake_docx = SimpleUploadedFile("notes.docx", self.make_zip_payload({"random.txt": "text"}), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        valid_docx = SimpleUploadedFile("notes.docx", self.make_zip_payload({"[Content_Types].xml": "types", "word/document.xml": "document"}), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertIsNotNone(ensure_upload(fake_docx))
        self.assertIsNone(ensure_upload(valid_docx))

    def test_accepts_utf16_text_with_bom(self):
        upload = SimpleUploadedFile("lesson.txt", "Salom, o‘quvchi".encode("utf-16"))
        self.assertIsNone(ensure_upload(upload))

    def test_rejects_corrupted_image_with_valid_header(self):
        upload = SimpleUploadedFile("broken.png", b"\x89PNG\r\n\x1a\nnot-an-image")
        self.assertIsNotNone(ensure_upload(upload))

    def test_rejects_corrupted_jpeg_with_valid_header(self):
        upload = SimpleUploadedFile("broken.jpg", b"\xff\xd8\xffnot-an-image")
        self.assertIsNotNone(ensure_upload(upload))

    def test_rejects_empty_and_binary_text_files(self):
        empty = SimpleUploadedFile("empty.txt", b"", content_type="text/plain")
        binary = SimpleUploadedFile("binary.txt", b"hello\x00world", content_type="text/plain")
        self.assertIsNotNone(ensure_upload(empty))
        self.assertIsNotNone(ensure_upload(binary))

    def test_rejects_zip_extension_with_invalid_archive(self):
        invalid_zip = SimpleUploadedFile("lesson.zip", b"PK\x03\x04not-a-real-archive", content_type="application/zip")
        self.assertIsNotNone(ensure_upload(invalid_zip))

    def test_rejects_high_compression_ratio_zip_archive(self):
        archive = self.make_zip_payload({"large.txt": "A" * (5 * 1024 * 1024)})
        upload = SimpleUploadedFile("archive.zip", archive, content_type="application/zip")
        self.assertIsNotNone(ensure_upload(upload))

    def test_rejects_old_office_extension_without_ole_signature(self):
        fake_doc = SimpleUploadedFile("lesson.doc", b"just text", content_type="application/msword")
        self.assertIsNotNone(ensure_upload(fake_doc))

    def test_rejects_oversized_upload(self):
        oversized = SimpleUploadedFile("large.txt", b"a" * (10 * 1024 * 1024 + 1), content_type="text/plain")
        self.assertIn("10 MB", ensure_upload(oversized))

    def test_material_model_validation_rejects_mislabeled_file(self):
        material = Material(
            title="Noto‘g‘ri PDF", teaching_assignment=self.teaching,
            uploaded_by=self.teacher,
            file=SimpleUploadedFile("fake.pdf", b"not really a PDF", content_type="application/pdf"),
        )
        with self.assertRaises(ValidationError):
            material.full_clean()

    def test_assignment_model_validation_rejects_mislabeled_attachment(self):
        assignment = Assignment(
            teaching_assignment=self.teaching, title="Fayl test", description="Test",
            due_at=timezone.now() + timedelta(days=1), max_score=100,
            created_by=self.teacher,
            attachment=SimpleUploadedFile("fake.pdf", b"not really a PDF", content_type="application/pdf"),
        )
        with self.assertRaises(ValidationError):
            assignment.full_clean()

    def test_submission_model_validation_rejects_mislabeled_attachment(self):
        submission = Submission(
            assignment=self.assignment, student=self.student,
            answer_text="Javob", attachment=SimpleUploadedFile(
                "fake.pdf", b"not really a PDF", content_type="application/pdf"
            ),
        )
        with self.assertRaises(ValidationError):
            submission.full_clean()


class AuditTrailTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user(
            username="audit-admin", password="StrongPassword2026!", role=User.Role.ADMIN
        )
        self.teacher = User.objects.create_user(
            username="audit-teacher", password="StrongPassword2026!", role=User.Role.TEACHER
        )
        self.student = User.objects.create_user(
            username="audit-student", password="StrongPassword2026!", role=User.Role.STUDENT
        )

    def test_mutating_api_request_is_audited_without_storing_payload(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            "/api/v1/admin/groups/create/",
            data=json.dumps({"name": "Audit Group", "code": "AUDIT-01", "description": "Do not store this body"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.headers.get("X-Request-ID"))
        event = AuditEvent.objects.get(path="/api/v1/admin/groups/create/")
        self.assertEqual(event.actor, self.admin)
        self.assertEqual(event.method, "POST")
        self.assertEqual(event.status_code, 201)
        self.assertEqual(str(event.request_id), response.headers["X-Request-ID"])
        self.assertFalse(hasattr(event, "request_body"))
        self.assertNotIn("Do not store this body", str(event))

    def test_audit_feed_is_admin_only(self):
        self.client.force_login(self.teacher)
        denied = self.client.get("/api/v1/admin/audit-events/")
        self.assertEqual(denied.status_code, 403)
        self.client.force_login(self.student)
        denied_student = self.client.get("/api/v1/admin/audit-events/")
        self.assertEqual(denied_student.status_code, 403)

    def test_audit_feed_is_paginated_and_searchable(self):
        for index in range(5):
            AuditEvent.objects.create(
                actor=self.admin, method="POST", path=f"/api/v1/admin/groups/{index}/",
                status_code=201,
            )
        self.client.force_login(self.admin)
        response = self.client.get("/api/v1/admin/audit-events/?page=2&page_size=2&q=groups")
        self.assertEqual(response.status_code, 200)
        payload = response.json()["data"]
        self.assertEqual(payload["pagination"]["count"], 5)
        self.assertEqual(payload["pagination"]["page"], 2)
        self.assertEqual(len(payload["items"]), 2)
        self.assertTrue(payload["pagination"]["has_previous"])
        self.assertTrue(payload["pagination"]["has_next"])

    def test_audit_feed_rejects_invalid_pagination(self):
        self.client.force_login(self.admin)
        response = self.client.get("/api/v1/admin/audit-events/?page=0&page_size=500")
        self.assertEqual(response.status_code, 400)

    def test_read_only_requests_receive_request_id_but_are_not_audited(self):
        self.client.force_login(self.admin)
        response = self.client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers.get("X-Request-ID"))
        self.assertEqual(AuditEvent.objects.count(), 0)


class APIPerformanceTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username="perf-student", password="StrongPassword2026!", role=User.Role.STUDENT
        )
        self.teacher = User.objects.create_user(
            username="perf-teacher", password="StrongPassword2026!", role=User.Role.TEACHER
        )
        self.group = StudyGroup.objects.create(name="Performance Group", code="PERF-01")
        self.subject = Subject.objects.create(name="Performance Subject", code="PERF-SUB")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher
        )
        GroupMembership.objects.create(group=self.group, student=self.student)

    def test_student_assignment_list_uses_bounded_query_count(self):
        Assignment.objects.bulk_create([
            Assignment(
                teaching_assignment=self.teaching, title=f"Task {index}", description="Test",
                due_at=timezone.now() + timedelta(days=2), max_score=100,
                created_by=self.teacher, is_published=True,
            )
            for index in range(12)
        ])
        created = list(Assignment.objects.filter(teaching_assignment=self.teaching).order_by("id"))
        Submission.objects.bulk_create([
            Submission(assignment=item, student=self.student, answer_text="Submitted")
            for item in created[:6]
        ])
        self.client.force_login(self.student)
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/api/v1/assignments/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["data"]), 12)
        self.assertLessEqual(len(queries), 6, f"Unexpected N+1 query count: {len(queries)}")

    def test_admin_group_counts_use_one_annotated_query(self):
        for index in range(8):
            StudyGroup.objects.create(name=f"Perf Group {index}", code=f"PG-{index:02d}")
        admin = User.objects.create_user(
            username="perf-admin", password="StrongPassword2026!", role=User.Role.ADMIN
        )
        self.client.force_login(admin)
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/api/v1/admin/groups/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["data"]), 9)
        self.assertLessEqual(len(queries), 4, f"Unexpected per-group query count: {len(queries)}")


class AuthRateLimitCleanupTests(TestCase):
    def _old_bucket(self, key, *, days_old=3):
        item = AuthRateLimit.objects.create(key=key * 64, attempts=2)
        AuthRateLimit.objects.filter(pk=item.pk).update(updated_at=timezone.now() - timedelta(days=days_old))
        return item

    def test_cleanup_dry_run_does_not_delete_expired_buckets(self):
        old_bucket = self._old_bucket("a")
        output = io.StringIO()
        call_command("cleanup_auth_rate_limits", dry_run=True, stdout=output)
        self.assertTrue(AuthRateLimit.objects.filter(pk=old_bucket.pk).exists())
        self.assertIn("would be removed", output.getvalue())

    def test_cleanup_removes_only_buckets_older_than_two_days(self):
        old_bucket = self._old_bucket("b", days_old=4)
        recent_bucket = AuthRateLimit.objects.create(key="c" * 64, attempts=1)
        call_command("cleanup_auth_rate_limits", verbosity=0)
        self.assertFalse(AuthRateLimit.objects.filter(pk=old_bucket.pk).exists())
        self.assertTrue(AuthRateLimit.objects.filter(pk=recent_bucket.pk).exists())

    def test_cleanup_works_in_bounded_batches(self):
        buckets = [self._old_bucket(chr(100 + index), days_old=4) for index in range(5)]
        call_command("cleanup_auth_rate_limits", batch_size=2, verbosity=0)
        self.assertFalse(AuthRateLimit.objects.filter(pk__in=[item.pk for item in buckets]).exists())

    def test_cleanup_rejects_invalid_batch_size(self):
        with self.assertRaises(CommandError):
            call_command("cleanup_auth_rate_limits", batch_size=0, verbosity=0)

    def test_cleanup_does_not_delete_bucket_refreshed_after_batch_selection(self):
        from accounts.management.commands.cleanup_auth_rate_limits import delete_expired_rate_limit_batch

        bucket = self._old_bucket("z", days_old=4)
        selected_ids = [bucket.pk]
        cutoff = timezone.now() - timedelta(days=2)
        AuthRateLimit.objects.filter(pk=bucket.pk).update(updated_at=timezone.now())
        deleted = delete_expired_rate_limit_batch(selected_ids, cutoff)
        self.assertEqual(deleted, 0)
        self.assertTrue(AuthRateLimit.objects.filter(pk=bucket.pk).exists())


class AuditRetentionCommandTests(TestCase):
    def _create_old_event(self, *, days_old=45, path="/api/v1/admin/groups/create/"):
        event = AuditEvent.objects.create(
            method="POST", path=path, status_code=201,
        )
        AuditEvent.objects.filter(pk=event.pk).update(
            created_at=timezone.now() - timedelta(days=days_old)
        )
        return event

    def test_prune_command_deletes_old_events_in_small_batches(self):
        old_one = self._create_old_event(days_old=46)
        old_two = self._create_old_event(days_old=60)
        recent = AuditEvent.objects.create(
            method="POST", path="/api/v1/admin/groups/recent/", status_code=201,
        )
        call_command("prune_audit_events", days=30, batch_size=1, verbosity=0)
        self.assertFalse(AuditEvent.objects.filter(pk__in=[old_one.pk, old_two.pk]).exists())
        self.assertTrue(AuditEvent.objects.filter(pk=recent.pk).exists())

    def test_prune_command_dry_run_does_not_delete_events(self):
        old_event = self._create_old_event(days_old=90)
        output = io.StringIO()
        call_command("prune_audit_events", days=30, dry_run=True, stdout=output)
        self.assertTrue(AuditEvent.objects.filter(pk=old_event.pk).exists())
        self.assertIn("would be deleted", output.getvalue())

    def test_prune_command_rejects_too_short_retention(self):
        with self.assertRaises(CommandError):
            call_command("prune_audit_events", days=29)

    @override_settings(AUDIT_LOG_RETENTION_DAYS=30)
    def test_prune_command_uses_configured_default_retention(self):
        old_event = self._create_old_event(days_old=31)
        recent = self._create_old_event(days_old=29, path="/api/v1/admin/groups/recent/")
        call_command("prune_audit_events", verbosity=0)
        self.assertFalse(AuditEvent.objects.filter(pk=old_event.pk).exists())
        self.assertTrue(AuditEvent.objects.filter(pk=recent.pk).exists())

    def test_prune_command_rejects_invalid_batch_size(self):
        with self.assertRaises(CommandError):
            call_command("prune_audit_events", days=30, batch_size=0)

    def test_prune_does_not_delete_event_refreshed_after_batch_selection(self):
        from api.management.commands.prune_audit_events import delete_old_audit_batch

        event = self._create_old_event(days_old=90)
        selected_ids = [event.pk]
        cutoff = timezone.now() - timedelta(days=30)
        AuditEvent.objects.filter(pk=event.pk).update(created_at=timezone.now())
        deleted = delete_old_audit_batch(selected_ids, cutoff)
        self.assertEqual(deleted, 0)
        self.assertTrue(AuditEvent.objects.filter(pk=event.pk).exists())


class PaginatedLearningApiTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user(
            username="page-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.teacher = User.objects.create_user(
            username="page-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username="page-student", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        self.group = StudyGroup.objects.create(name="Page Group", code="PAGE-01")
        self.subject = Subject.objects.create(name="Page Informatics", code="PAGE-INFO")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        GroupMembership.objects.create(group=self.group, student=self.student)
        self.assignments = [
            Assignment.objects.create(
                teaching_assignment=self.teaching,
                title=f"Pagination Task {index:02d}",
                description="Pagination test description",
                due_at=timezone.now() + timedelta(days=index + 1),
                created_by=self.teacher,
            )
            for index in range(5)
        ]

    def test_student_assignment_list_supports_pagination_and_keeps_legacy_shape(self):
        self.client.force_login(self.student)
        legacy = self.client.get("/api/v1/assignments/")
        self.assertEqual(legacy.status_code, 200)
        self.assertIsInstance(legacy.json()["data"], list)

        response = self.client.get("/api/v1/assignments/?page=2&page_size=2")
        payload = response.json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["pagination"]["count"], 5)
        self.assertEqual(payload["pagination"]["page"], 2)
        self.assertEqual(len(payload["items"]), 2)

    def test_teacher_submission_list_supports_search_and_pagination(self):
        for assignment in self.assignments:
            Submission.objects.create(assignment=assignment, student=self.student, answer_text="Submitted")
        self.client.force_login(self.teacher)
        response = self.client.get("/api/v1/teacher/submissions/?page=1&page_size=2&q=Pagination")
        payload = response.json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["pagination"]["count"], 5)
        self.assertEqual(len(payload["items"]), 2)

    def test_grades_page_preserves_average_for_all_records(self):
        for index, assignment in enumerate(self.assignments, start=1):
            Submission.objects.create(
                assignment=assignment, student=self.student, answer_text="Work",
                status=Submission.Status.GRADED, score=Decimal(index * 10),
            )
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/grades/?page=1&page_size=2")
        payload = response.json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["pagination"]["count"], 5)
        self.assertEqual(len(payload["items"]), 2)
        self.assertEqual(payload["average"], 30.0)

    def test_admin_user_page_filters_by_role_and_search(self):
        self.client.force_login(self.admin)
        response = self.client.get("/api/v1/admin/users/?page=1&page_size=2&role=STUDENT&q=page-student")
        payload = response.json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["pagination"]["count"], 1)
        self.assertEqual(payload["items"][0]["username"], "page-student")

    def test_notifications_support_pagination_and_remain_private(self):
        for index in range(3):
            UserNotification.objects.create(
                recipient=self.student, actor=self.teacher, kind=UserNotification.Kind.SYSTEM,
                title=f"Page notification {index}", body="Student notification",
            )
        UserNotification.objects.create(
            recipient=self.teacher, actor=self.admin, kind=UserNotification.Kind.SYSTEM,
            title="Private teacher notification", body="Must not leak",
        )
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/notifications/?page=1&page_size=2")
        payload = response.json()["data"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["pagination"]["count"], 3)
        self.assertEqual(len(payload["items"]), 2)
        self.assertTrue(all("Page notification" in item["title"] for item in payload["items"]))
        self.assertNotIn("Private teacher notification", [item["title"] for item in payload["items"]])

    def test_material_and_announcement_lists_support_pagination(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from academics.models import Material

        for index in range(3):
            Material.objects.create(
                title=f"Page Material {index}", teaching_assignment=self.teaching,
                file=SimpleUploadedFile(f"page-{index}.pdf", b"%PDF-1.4 test"), uploaded_by=self.teacher,
            )
            Announcement.objects.create(
                title=f"Page Announcement {index}", body="Announcement body",
                author=self.admin, group=self.group,
            )
        self.client.force_login(self.student)
        materials = self.client.get("/api/v1/materials/?page=1&page_size=2")
        announcements = self.client.get("/api/v1/announcements/?page=2&page_size=2")
        self.assertEqual(materials.json()["data"]["pagination"]["count"], 3)
        self.assertEqual(len(materials.json()["data"]["items"]), 2)
        self.assertEqual(announcements.json()["data"]["pagination"]["count"], 3)
        self.assertEqual(len(announcements.json()["data"]["items"]), 1)

    def test_paginated_lists_reject_invalid_page_values(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/assignments/?page=0&page_size=1000")
        self.assertEqual(response.status_code, 400)


class StreamingCsvExportTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.student = User.objects.create_user(
            username="csv-stream-student", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        self.teacher = User.objects.create_user(
            username="csv-stream-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
        )
        group = StudyGroup.objects.create(name="CSV Stream Group", code="CSV-01")
        subject = Subject.objects.create(name="CSV Stream Subject", code="CSV-SUB")
        teaching = TeachingAssignment.objects.create(group=group, subject=subject, teacher=self.teacher)
        self.assignment = Assignment.objects.create(
            teaching_assignment=teaching, title=" =1+1", description="CSV injection test",
            due_at=timezone.now() + timedelta(days=1), created_by=self.teacher,
        )
        Submission.objects.create(
            assignment=self.assignment, student=self.student, answer_text="Done",
            status=Submission.Status.GRADED, score=Decimal("90"), feedback=" @SUM(A1:A2)",
        )

    def test_csv_report_is_streamed_with_bom_and_formula_protection(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/reports/export/?kind=grades")
        self.assertTrue(response.streaming)
        content = b"".join(response.streaming_content)
        self.assertTrue(content.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"' =1+1", content)
        self.assertIn(b"' @SUM(A1:A2)", content)
        self.assertIn("no-store", response["Cache-Control"])
        response.close()

    def test_csv_formula_guard_handles_unicode_leading_whitespace(self):
        self.assignment.title = "\u00a0=1+1"
        self.assignment.save(update_fields=["title"])
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/reports/export/?kind=grades")
        content = b"".join(response.streaming_content)
        self.assertIn("'\u00a0=1+1".encode("utf-8"), content)
        response.close()

    def test_user_export_remains_admin_only(self):
        self.client.force_login(self.student)
        response = self.client.get("/api/v1/reports/export/?kind=users")
        self.assertEqual(response.status_code, 403)


class PrivateUploadLifecycleTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="file-life-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
        )
        self.student = User.objects.create_user(
            username="file-life-student", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        self.group = StudyGroup.objects.create(name="File Lifecycle Group", code="FILE-LIFE")
        self.subject = Subject.objects.create(name="File Lifecycle Subject", code="FILE-LIFE-SUB")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        GroupMembership.objects.create(group=self.group, student=self.student)

    def test_replacing_material_file_removes_old_blob_after_commit(self):
        with TemporaryDirectory(prefix="edutrack-file-lifecycle-") as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                item = Material.objects.create(
                    title="Lifecycle material", teaching_assignment=self.teaching,
                    file=SimpleUploadedFile("first.pdf", b"%PDF-1.4 first"), uploaded_by=self.teacher,
                )
                old_name = item.file.name
                old_path = Path(media_root) / old_name
                self.assertTrue(old_path.exists())
                with self.captureOnCommitCallbacks(execute=True):
                    item.file = SimpleUploadedFile("second.pdf", b"%PDF-1.4 second")
                    item.save(update_fields=["file"])
                self.assertFalse(old_path.exists())
                self.assertTrue((Path(media_root) / item.file.name).exists())

    def test_deleting_assignment_and_submission_removes_private_blobs(self):
        with TemporaryDirectory(prefix="edutrack-file-delete-") as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                assignment = Assignment.objects.create(
                    teaching_assignment=self.teaching, title="Attachment task", description="Task",
                    due_at=timezone.now() + timedelta(days=1), created_by=self.teacher,
                    attachment=SimpleUploadedFile("task.pdf", b"%PDF-1.4 task"),
                )
                submission = Submission.objects.create(
                    assignment=assignment, student=self.student, answer_text="Answer",
                    attachment=SimpleUploadedFile("answer.pdf", b"%PDF-1.4 answer"),
                )
                assignment_path = Path(media_root) / assignment.attachment.name
                submission_path = Path(media_root) / submission.attachment.name
                self.assertTrue(assignment_path.exists())
                self.assertTrue(submission_path.exists())
                with self.captureOnCommitCallbacks(execute=True):
                    submission.delete()
                    assignment.delete()
                self.assertFalse(assignment_path.exists())
                self.assertFalse(submission_path.exists())


class OperationalMonitoringTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="ops-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
            first_name="Ops", last_name="Admin",
        )
        self.student = User.objects.create_user(
            username="ops-student", password="StrongPassword2026!", role=User.Role.STUDENT,
        )

    def test_liveness_probe_does_not_depend_on_database(self):
        response = self.client.get("/api/v1/health/live/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["status"], "alive")
        self.assertIn("no-store", response["Cache-Control"])

    def test_operations_endpoint_is_admin_only(self):
        self.client.force_login(self.student)
        denied = self.client.get("/api/v1/admin/operations/")
        self.assertEqual(denied.status_code, 403)
        self.client.force_login(self.admin)
        with patch("api.views.scanner_probe", return_value={"status": "ok", "ok": True}), \
             patch("api.views.media_probe", return_value={"status": "ok", "ok": True, "free_bytes": 1000, "total_bytes": 2000, "free_percent": 50.0}), \
             patch("api.views.backup_probe", return_value={"status": "ok", "ok": True, "free_bytes": 1000, "total_bytes": 2000, "latest_backup_age_hours": 1.0}):
            response = self.client.get("/api/v1/admin/operations/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["status"], "healthy")
        self.assertIn("uploads", response.json()["data"])

    def test_structured_formatter_redacts_credentials_and_includes_request_id(self):
        import logging
        record = logging.LogRecord("test", logging.INFO, __file__, 1, "database password=DoNotLogThis", (), None)
        record.request_id = "request-123"
        rendered = JSONFormatter().format(record)
        self.assertIn('"request_id":"request-123"', rendered)
        self.assertNotIn("DoNotLogThis", rendered)

    def test_operational_alert_state_has_unique_key(self):
        OperationalAlert.objects.create(key="scanner-down", details={"message": "offline"})
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                OperationalAlert.objects.create(key="scanner-down", details={"message": "again"})

    def test_check_operations_dry_run_does_not_persist_alerts(self):
        from io import StringIO
        with patch("api.management.commands.check_operations.scanner_probe", return_value={"status": "unavailable", "ok": False}), \
             patch("api.management.commands.check_operations.media_probe", return_value={"status": "ok", "ok": True, "free_bytes": 10**9}):
            call_command("check_operations", dry_run=True, stdout=StringIO())
        self.assertFalse(OperationalAlert.objects.exists())

    def test_check_operations_persists_and_resolves_scanner_alert(self):
        from io import StringIO
        with patch("api.management.commands.check_operations.scanner_probe", return_value={"status": "unavailable", "ok": False}), \
             patch("api.management.commands.check_operations.media_probe", return_value={"status": "ok", "ok": True, "free_bytes": 10**9}):
            call_command("check_operations", stdout=StringIO())
        alert = OperationalAlert.objects.get(key="clamav_unavailable")
        self.assertIsNone(alert.resolved_at)
        with patch("api.management.commands.check_operations.scanner_probe", return_value={"status": "ok", "ok": True}), \
             patch("api.management.commands.check_operations.media_probe", return_value={"status": "ok", "ok": True, "free_bytes": 10**9}):
            call_command("check_operations", stdout=StringIO())
        alert.refresh_from_db()
        self.assertIsNotNone(alert.resolved_at)


class AdminManagementCrudTests(TestCase):
    """Regression coverage for safe admin CRUD and bounded management lists."""

    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_user(
            username="crud-admin", password="StrongPassword2026!", role=User.Role.ADMIN,
        )
        self.teacher = User.objects.create_user(
            username="crud-teacher", password="StrongPassword2026!", role=User.Role.TEACHER,
            first_name="Malika", last_name="Karimova",
        )
        self.student = User.objects.create_user(
            username="crud-student", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        self.group = StudyGroup.objects.create(name="CRUD Group", code="CRUD-01")
        self.subject = Subject.objects.create(name="CRUD Subject", code="CRUD-SUB")
        self.teaching = TeachingAssignment.objects.create(
            group=self.group, subject=self.subject, teacher=self.teacher,
        )
        self.schedule = ScheduleEntry.objects.create(
            teaching_assignment=self.teaching, weekday=0,
            start_time=time(9, 0), end_time=time(10, 0), room="A-101",
        )
        self.client.force_login(self.admin)

    def api_patch(self, path, payload):
        return self.client.patch(path, data=json.dumps(payload), content_type="application/json")

    def test_group_update_and_delete_archive_without_cascading_academic_records(self):
        response = self.api_patch(f"/api/v1/admin/groups/{self.group.pk}/", {"name": "Updated CRUD Group"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(StudyGroup.objects.get(pk=self.group.pk).name, "Updated CRUD Group")
        archived = self.client.delete(f"/api/v1/admin/groups/{self.group.pk}/")
        self.assertEqual(archived.status_code, 200)
        self.group.refresh_from_db()
        self.assertFalse(self.group.is_active)
        self.assertTrue(TeachingAssignment.objects.filter(pk=self.teaching.pk).exists())
        self.assertTrue(ScheduleEntry.objects.filter(pk=self.schedule.pk).exists())

    def test_group_update_rejects_unknown_fields_and_invalid_active_flag(self):
        unknown = self.api_patch(f"/api/v1/admin/groups/{self.group.pk}/", {"owner": 1})
        invalid = self.api_patch(f"/api/v1/admin/groups/{self.group.pk}/", {"is_active": "perhaps"})
        self.assertEqual(unknown.status_code, 400)
        self.assertEqual(invalid.status_code, 400)

    def test_subject_update_and_delete_guard_preserve_linked_history(self):
        response = self.api_patch(f"/api/v1/admin/subjects/{self.subject.pk}/", {"color": "#123456"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Subject.objects.get(pk=self.subject.pk).color, "#123456")
        blocked = self.client.delete(f"/api/v1/admin/subjects/{self.subject.pk}/")
        self.assertEqual(blocked.status_code, 409)
        self.assertTrue(Subject.objects.filter(pk=self.subject.pk).exists())
        unused = Subject.objects.create(name="Unused CRUD Subject", code="CRUD-UNUSED")
        removed = self.client.delete(f"/api/v1/admin/subjects/{unused.pk}/")
        self.assertEqual(removed.status_code, 200)
        self.assertFalse(Subject.objects.filter(pk=unused.pk).exists())

    def test_teaching_assignment_delete_is_blocked_when_schedule_exists(self):
        response = self.client.delete(f"/api/v1/admin/teaching-assignments/{self.teaching.pk}/")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(TeachingAssignment.objects.filter(pk=self.teaching.pk).exists())

    def test_schedule_update_validates_conflicts_and_delete_works(self):
        another_group = StudyGroup.objects.create(name="Other CRUD Group", code="CRUD-02")
        another_subject = Subject.objects.create(name="Other CRUD Subject", code="CRUD-02S")
        other_teaching = TeachingAssignment.objects.create(
            group=another_group, subject=another_subject, teacher=self.teacher,
        )
        ScheduleEntry.objects.create(
            teaching_assignment=other_teaching, weekday=0,
            start_time=time(10, 0), end_time=time(11, 0), room="B-101",
        )
        conflict = self.api_patch(
            f"/api/v1/admin/schedule/{self.schedule.pk}/",
            {"start_time": "09:30", "end_time": "10:30"},
        )
        self.assertEqual(conflict.status_code, 400)
        valid = self.api_patch(f"/api/v1/admin/schedule/{self.schedule.pk}/", {"room": "A-202"})
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(ScheduleEntry.objects.get(pk=self.schedule.pk).room, "A-202")
        removed = self.client.delete(f"/api/v1/admin/schedule/{self.schedule.pk}/")
        self.assertEqual(removed.status_code, 200)
        self.assertFalse(ScheduleEntry.objects.filter(pk=self.schedule.pk).exists())

    def test_management_lists_support_search_and_server_side_pagination(self):
        for index in range(4):
            StudyGroup.objects.create(name=f"Search Cohort {index}", code=f"SC-{index}")
            Subject.objects.create(name=f"Search Subject {index}", code=f"SS-{index}")
        group_response = self.client.get("/api/v1/admin/groups/?page=1&page_size=2&q=Search")
        subject_response = self.client.get("/api/v1/admin/subjects/?page=2&page_size=2&q=Search")
        teaching_response = self.client.get("/api/v1/admin/teaching-assignments/?page=1&page_size=5&q=Malika")
        schedule_response = self.client.get("/api/v1/admin/schedule/?page=1&page_size=5&q=A-101")
        self.assertEqual(group_response.json()["data"]["pagination"]["count"], 4)
        self.assertEqual(len(group_response.json()["data"]["items"]), 2)
        self.assertEqual(subject_response.json()["data"]["pagination"]["count"], 4)
        self.assertEqual(len(subject_response.json()["data"]["items"]), 2)
        self.assertEqual(teaching_response.json()["data"]["pagination"]["count"], 1)
        self.assertEqual(schedule_response.json()["data"]["pagination"]["count"], 1)

    def test_management_crud_remains_admin_only(self):
        self.client.force_login(self.student)
        response = self.api_patch(f"/api/v1/admin/groups/{self.group.pk}/", {"name": "Forbidden"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(StudyGroup.objects.get(pk=self.group.pk).name, "CRUD Group")

    def test_data_retention_inventory_is_read_only(self):
        from io import StringIO
        before = {
            "users": User.objects.count(),
            "audit": AuditEvent.objects.count(),
            "notifications": UserNotification.objects.count(),
        }
        output = StringIO()
        call_command("audit_data_retention", "--json", stdout=output)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["mode"], "read-only")
        self.assertFalse(payload["deletion_performed"])
        self.assertEqual(before["users"], User.objects.count())
        self.assertEqual(before["audit"], AuditEvent.objects.count())
        self.assertEqual(before["notifications"], UserNotification.objects.count())
