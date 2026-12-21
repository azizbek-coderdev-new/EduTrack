from django.test import TestCase, override_settings
from django.urls import reverse

from .models import User


class AccountFlowTests(TestCase):
    def test_public_registration_always_creates_student(self):
        response = self.client.post(reverse("register"), {
            "username": "new-student",
            "first_name": "Yangi",
            "last_name": "Oquvchi",
            "email": "student@example.test",
            "password1": "EduTrackStrong2026!",
            "password2": "EduTrackStrong2026!",
            # Even a forged role field must not grant elevated access.
            "role": User.Role.ADMIN,
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="new-student")
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_student_cannot_open_teacher_assignment_creation(self):
        student = User.objects.create_user(
            username="student", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.client.force_login(student)
        response = self.client.get(reverse("assignments:create"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dashboard:index"))

    def test_admin_role_gets_staff_access_but_teacher_does_not(self):
        admin = User.objects.create_user(
            username="admin", password="StrongPass123!", role=User.Role.ADMIN
        )
        teacher = User.objects.create_user(
            username="teacher", password="StrongPass123!", role=User.Role.TEACHER
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.has_perm("academics.add_studygroup"))
        self.assertFalse(teacher.is_staff)


class DemoSeedSafetyTests(TestCase):
    @override_settings(DEBUG=False)
    def test_seed_demo_refuses_production_mode(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("seed_demo")
        self.assertFalse(User.objects.filter(username="admin-demo").exists())


class UserModelInvariantTests(TestCase):
    def test_custom_user_model_is_concrete(self):
        self.assertFalse(User._meta.abstract)

    def test_partial_role_update_keeps_staff_flag_in_sync(self):
        user = User.objects.create_user(
            username="partial-role-user", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        self.assertFalse(user.is_staff)
        user.role = User.Role.ADMIN
        user.save(update_fields=["role"])
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.is_staff)

    def test_partial_superuser_update_persists_admin_role_and_staff_flag(self):
        user = User.objects.create_user(
            username="partial-superuser-user", password="StrongPassword2026!", role=User.Role.STUDENT,
        )
        user.is_superuser = True
        user.save(update_fields=["is_superuser"])
        user.refresh_from_db()
        self.assertTrue(user.is_superuser)
        self.assertEqual(user.role, User.Role.ADMIN)
        self.assertTrue(user.is_staff)
