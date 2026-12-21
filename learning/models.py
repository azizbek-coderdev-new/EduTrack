from django.conf import settings
from django.db import models


class Topic(models.Model):
    teaching = models.ForeignKey("academics.TeachingAssignment", on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]


class Quiz(models.Model):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="quizzes")
    title = models.CharField(max_length=180)
    published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField(max_length=500)
    options = models.JSONField()
    correct_index = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["id"]


class Attempt(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quiz_attempts")
    answers = models.JSONField()
    correct = models.PositiveIntegerField()
    total = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class Comment(models.Model):
    assignment = models.ForeignKey("assignments.Assignment", on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class Certificate(models.Model):
    teaching = models.ForeignKey("academics.TeachingAssignment", on_delete=models.CASCADE)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    percentage = models.DecimalField(max_digits=5, decimal_places=1)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["teaching", "student"], name="learning_unique_certificate")]


class NotificationPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preference")
    email_enabled = models.BooleanField(default=False)
    telegram_enabled = models.BooleanField(default=False)
    telegram_chat_id = models.CharField(max_length=32, blank=True)


class Delivery(models.Model):
    notification = models.ForeignKey("academics.UserNotification", on_delete=models.CASCADE, related_name="deliveries")
    channel = models.CharField(max_length=12, choices=[("email", "Email"), ("telegram", "Telegram")])
    sent_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=180, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["notification", "channel"], name="learning_unique_delivery")]
