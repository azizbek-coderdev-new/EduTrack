import json
from datetime import timedelta, time
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from academics.models import StudyGroup, Subject, TeachingAssignment, GroupMembership, ScheduleEntry, UserNotification
from assignments.models import Assignment, Submission
from .models import Topic, Quiz, Question, Attempt, Comment, Certificate, NotificationPreference, Delivery
from .delivery import enqueue_deliveries

User = get_user_model()
BASE = "/api/v1/learning/"


class LearningWorkflowTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username="teacher", role="TEACHER")
        self.student = User.objects.create_user(username="student", role="STUDENT", email="student@example.test")
        group = StudyGroup.objects.create(name="Group", code="G")
        subject = Subject.objects.create(name="Math", code="M")
        self.teaching = TeachingAssignment.objects.create(group=group, subject=subject, teacher=self.teacher)
        GroupMembership.objects.create(group=group, student=self.student)
        self.assignment = Assignment.objects.create(teaching_assignment=self.teaching, title="Task", description="Work",
            due_at=timezone.now() + timedelta(days=2), max_score=100, created_by=self.teacher, is_published=True)

    def post(self, path, data):
        return self.client.post(BASE + path, data=json.dumps(data), content_type="application/json")

    def test_topic_quiz_and_attempt(self):
        self.client.force_login(self.teacher)
        response = self.post("topics/", {"teaching": self.teaching.pk, "title": "Algebra", "position": 1})
        self.assertEqual(response.status_code, 201)
        topic = Topic.objects.get(pk=response.json()["data"]["id"])
        response = self.post("quizzes/", {"topic": topic.pk, "title": "Quiz", "questions": [
            {"text": "2 + 2?", "options": ["3", "4"], "correct_index": 1}
        ]})
        self.assertEqual(response.status_code, 201)
        quiz = Quiz.objects.get(pk=response.json()["data"]["id"])
        question = quiz.questions.get()
        self.client.force_login(self.student)
        listed = self.client.get(BASE + "topics/").json()["data"]
        self.assertEqual(listed[0]["quizzes"][0]["title"], "Quiz")
        result = self.post(f"quizzes/{quiz.pk}/submit/", {"answers": {str(question.pk): 1}})
        self.assertEqual(result.json()["data"]["correct"], 1)
        self.assertEqual(Attempt.objects.get(student=self.student).total, 1)

    def test_comments_and_progress_certificate(self):
        self.client.force_login(self.student)
        self.assertEqual(self.post(f"assignments/{self.assignment.pk}/comments/", {"body": "Question"}).status_code, 201)
        self.assertEqual(len(self.client.get(BASE + f"assignments/{self.assignment.pk}/comments/").json()["data"]), 1)
        Submission.objects.create(assignment=self.assignment, student=self.student, status="GRADED",
                                  score=80, graded_by=self.teacher, graded_at=timezone.now())
        progress = self.client.get(BASE + "progress/").json()["data"]
        self.assertEqual(progress[0]["percentage"], 80)
        issued = self.post(f"certificates/{self.teaching.pk}/issue/", {}).json()["data"]["id"]
        self.assertEqual(Certificate.objects.count(), 1)
        pdf = self.client.get(BASE + f"certificates/{issued}/pdf/")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_calendar_includes_lessons_and_deadlines(self):
        ScheduleEntry.objects.create(teaching_assignment=self.teaching, weekday=0, start_time=time(9), end_time=time(10))
        self.client.force_login(self.student)
        events = self.client.get(BASE + "calendar/").json()["data"]
        self.assertEqual({e["kind"] for e in events}, {"lesson", "deadline"})

    def test_edit_topic_and_quiz_before_attempt(self):
        topic = Topic.objects.create(teaching=self.teaching, title="Original")
        quiz = Quiz.objects.create(topic=topic, title="Quiz", published=True)
        Question.objects.create(quiz=quiz, text="Old", options=["A", "B"], correct_index=0)
        self.client.force_login(self.teacher)
        response = self.client.patch(BASE + f"topics/{topic.pk}/", json.dumps({"title": "Updated"}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        topic.refresh_from_db()
        self.assertEqual(topic.title, "Updated")
        response = self.client.patch(BASE + f"quizzes/{quiz.pk}/", json.dumps({"title": "Updated quiz", "questions": [
            {"text": "New", "options": ["A", "B"], "correct_index": 1}
        ]}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(quiz.questions.get().text, "New")
        self.assertEqual(self.client.delete(BASE + f"quizzes/{quiz.pk}/").status_code, 200)
        self.assertEqual(self.client.delete(BASE + f"topics/{topic.pk}/").status_code, 200)

    @patch("learning.management.commands.deliver_notifications.send_mail")
    def test_email_preference_and_delivery(self, send_mail):
        self.client.force_login(self.student)
        self.assertEqual(self.post("preferences/", {"email_enabled": True}).status_code, 200)
        notification = UserNotification.objects.create(recipient=self.student, title="New", body="Work")
        enqueue_deliveries([notification])
        self.assertEqual(Delivery.objects.count(), 1)
        call_command("deliver_notifications", verbosity=0)
        send_mail.assert_called_once()
        self.assertIsNotNone(Delivery.objects.get().sent_at)
        call_command("deliver_notifications", verbosity=0)
        send_mail.assert_called_once()
