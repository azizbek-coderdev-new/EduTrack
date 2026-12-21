from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from reportlab.pdfgen import canvas
from io import BytesIO

from api.views import api_auth, api_roles, body_data, fail, ok
from academics.models import GroupMembership, TeachingAssignment, ScheduleEntry
from assignments.models import Assignment, Submission
from .models import Topic, Quiz, Question, Attempt, Comment, Certificate, NotificationPreference

User = get_user_model()


def visible_teachings(user):
    qs = TeachingAssignment.objects.select_related("subject", "group", "teacher")
    if user.role == User.Role.STUDENT:
        return qs.filter(group__memberships__student=user, group__is_active=True)
    if user.role == User.Role.TEACHER:
        return qs.filter(teacher=user)
    return qs


def positive_id(value):
    try:
        result = int(value)
        return result if result > 0 else None
    except (TypeError, ValueError, OverflowError):
        return None


def quiz_data(quiz, user):
    questions = []
    for q in quiz.questions.all():
        row = {"id": q.id, "text": q.text, "options": q.options}
        if user.role != User.Role.STUDENT:
            row["correct_index"] = q.correct_index
        questions.append(row)
    attempts = list(quiz.attempts.filter(student=user).values("id", "correct", "total", "created_at")[:5]) if user.role == User.Role.STUDENT else []
    return {"id": quiz.id, "title": quiz.title, "published": quiz.published, "questions": questions, "attempts": attempts,
            "has_attempts": quiz.attempts.exists() if user.role != User.Role.STUDENT else bool(attempts)}


@require_http_methods(["GET", "POST"])
@api_auth
def topics(request):
    teachings = visible_teachings(request.user)
    if request.method == "POST":
        if request.user.role == User.Role.STUDENT:
            return fail("Bu amal uchun ruxsatingiz yo‘q.", 403)
        data = body_data(request)
        teaching = teachings.filter(pk=positive_id(data.get("teaching"))).first()
        title = str(data.get("title", "")).strip()
        description = str(data.get("description", "")).strip()
        try:
            position = int(data.get("position", 0))
        except (TypeError, ValueError):
            return fail("Tartib raqami noto‘g‘ri.")
        if not teaching or not title or len(title) > 180 or position < 0 or position > 100000 or len(description) > 10000:
            return fail("Fan, mavzu nomi va tartib raqamini tekshiring.")
        topic = Topic.objects.create(teaching=teaching, title=title, description=description, position=position)
        return ok({"id": topic.id}, 201)
    qs = Topic.objects.filter(teaching__in=teachings).select_related("teaching__subject", "teaching__group").prefetch_related("quizzes__questions")
    rows = []
    for topic in qs:
        quizzes = [quiz_data(q, request.user) for q in topic.quizzes.all() if q.published or request.user.role != User.Role.STUDENT]
        rows.append({"id": topic.id, "title": topic.title, "description": topic.description, "position": topic.position,
                     "teaching": topic.teaching_id, "subject": topic.teaching.subject.name, "group": topic.teaching.group.name, "quizzes": quizzes})
    return ok(rows)


@require_http_methods(["POST"])
@api_roles(User.Role.TEACHER, User.Role.ADMIN)
def create_quiz(request):
    data = body_data(request)
    topic = Topic.objects.filter(pk=positive_id(data.get("topic")), teaching__in=visible_teachings(request.user)).first()
    title = str(data.get("title", "")).strip()
    questions = data.get("questions")
    if not topic or not title or len(title) > 180 or not isinstance(questions, list) or not 1 <= len(questions) <= 100:
        return fail("Mavzu, nom va 1–100 ta savol kiriting.")
    cleaned, error = clean_questions(questions)
    if error:
        return fail(error)
    with transaction.atomic():
        quiz = Quiz.objects.create(topic=topic, title=title, published=data.get("published", True) is True)
        for q in cleaned:
            q.quiz = quiz
        Question.objects.bulk_create(cleaned)
    return ok(quiz_data(quiz, request.user), 201)


def clean_questions(questions):
    if not isinstance(questions, list) or not 1 <= len(questions) <= 100:
        return [], "1–100 ta savol kiriting."
    cleaned = []
    for q in questions:
        if not isinstance(q, dict):
            return [], "Savol formati noto‘g‘ri."
        text = str(q.get("text", "")).strip()
        options = q.get("options")
        index = q.get("correct_index")
        if not text or len(text) > 500 or not isinstance(options, list) or not 2 <= len(options) <= 8:
            return [], "Har bir savolga 2–8 ta javob kiriting."
        if any(not isinstance(o, str) or not o.strip() or len(o) > 300 for o in options):
            return [], "Javob matnini tekshiring."
        if type(index) is not int or not 0 <= index < len(options):
            return [], "To‘g‘ri javob raqamini tekshiring."
        cleaned.append(Question(text=text, options=[o.strip() for o in options], correct_index=index))
    return cleaned, None


@require_http_methods(["PATCH", "DELETE"])
@api_roles(User.Role.TEACHER, User.Role.ADMIN)
def topic_detail(request, pk):
    topic = Topic.objects.filter(pk=pk, teaching__in=visible_teachings(request.user)).first()
    if not topic:
        return fail("Mavzu topilmadi.", 404)
    if request.method == "DELETE":
        if Attempt.objects.filter(quiz__topic=topic).exists():
            return fail("Natijalari mavjud mavzuni o‘chirib bo‘lmaydi.")
        topic.delete()
        return ok({"deleted": True})
    data = body_data(request)
    title = str(data.get("title", topic.title)).strip()
    description = str(data.get("description", topic.description)).strip()
    try:
        position = int(data.get("position", topic.position))
    except (TypeError, ValueError):
        return fail("Tartib raqami noto‘g‘ri.")
    if not title or len(title) > 180 or len(description) > 10000 or not 0 <= position <= 100000:
        return fail("Mavzu ma’lumotlarini tekshiring.")
    topic.title, topic.description, topic.position = title, description, position
    topic.save(update_fields=["title", "description", "position"])
    return ok({"id": topic.id})


@require_http_methods(["PATCH", "DELETE"])
@api_roles(User.Role.TEACHER, User.Role.ADMIN)
def quiz_detail(request, pk):
    with transaction.atomic():
        quiz = Quiz.objects.select_for_update().filter(pk=pk, topic__teaching__in=visible_teachings(request.user)).first()
        if not quiz:
            return fail("Test topilmadi.", 404)
        if quiz.attempts.exists():
            return fail("Natijalari mavjud testni o‘zgartirib bo‘lmaydi.")
        if request.method == "DELETE":
            quiz.delete()
            return ok({"deleted": True})
        data = body_data(request)
        title = str(data.get("title", quiz.title)).strip()
        if not title or len(title) > 180:
            return fail("Test nomini tekshiring.")
        questions, error = clean_questions(data.get("questions"))
        if error:
            return fail(error)
        quiz.title = title
        quiz.save(update_fields=["title"])
        quiz.questions.all().delete()
        for question in questions:
            question.quiz = quiz
        Question.objects.bulk_create(questions)
    return ok(quiz_data(quiz, request.user))


@require_http_methods(["POST"])
@api_roles(User.Role.STUDENT)
@transaction.atomic
def submit_quiz(request, pk):
    quiz = Quiz.objects.select_for_update().filter(pk=pk, published=True, topic__teaching__in=visible_teachings(request.user)).first()
    if not quiz:
        return fail("Test topilmadi.", 404)
    questions = list(quiz.questions.all())
    answers = body_data(request).get("answers")
    if not questions or not isinstance(answers, dict):
        return fail("Javoblarni kiriting.")
    correct = 0
    normalized = {}
    for q in questions:
        value = answers.get(str(q.id))
        if type(value) is not int or not 0 <= value < len(q.options):
            return fail("Barcha savollarga javob bering.")
        normalized[str(q.id)] = value
        correct += value == q.correct_index
    attempt = Attempt.objects.create(quiz=quiz, student=request.user, answers=normalized, correct=correct, total=len(questions))
    return ok({"id": attempt.id, "correct": correct, "total": len(questions)}, 201)


@require_http_methods(["GET", "POST"])
@api_auth
def comments(request, pk):
    assignment = Assignment.objects.filter(pk=pk, teaching_assignment__in=visible_teachings(request.user)).first()
    if not assignment or (request.user.role == User.Role.STUDENT and not assignment.is_published):
        return fail("Topshiriq topilmadi.", 404)
    if request.method == "POST":
        body = str(body_data(request).get("body", "")).strip()
        if not body or len(body) > 2000:
            return fail("Izoh 1–2000 belgidan iborat bo‘lsin.")
        item = Comment.objects.create(assignment=assignment, author=request.user, body=body)
        return ok({"id": item.id}, 201)
    return ok([{"id": c.id, "author": c.author.display_name, "body": c.body, "created_at": c.created_at}
               for c in assignment.comments.select_related("author")])


def course_stats(student, teaching):
    assignments = Assignment.objects.filter(teaching_assignment=teaching, is_published=True)
    graded = Submission.objects.filter(student=student, assignment__in=assignments, status=Submission.Status.GRADED)
    scores = list(graded.values_list("score", "assignment__max_score", "graded_at"))
    values = [float(score) / maximum * 100 for score, maximum, _ in scores if score is not None and maximum]
    percentage = round(sum(values) / len(values), 1) if values else 0
    months = {}
    for score, maximum, graded_at in scores:
        if score is None or not maximum or not graded_at:
            continue
        month = timezone.localtime(graded_at).strftime("%Y-%m")
        months.setdefault(month, []).append(float(score) / maximum * 100)
    history = [{"month": month, "percentage": round(sum(items) / len(items), 1)}
               for month, items in sorted(months.items())]
    return {"assignments": assignments.count(), "submitted": Submission.objects.filter(student=student, assignment__in=assignments).count(),
            "graded": len(scores), "percentage": percentage, "history": history}


@require_http_methods(["GET"])
@api_roles(User.Role.STUDENT)
def progress(request):
    rows = []
    for teaching in visible_teachings(request.user):
        rows.append({"teaching": teaching.id, "subject": teaching.subject.name, "group": teaching.group.name,
                     **course_stats(request.user, teaching)})
    return ok(rows)


@require_http_methods(["POST"])
@api_roles(User.Role.STUDENT)
def issue_certificate(request, pk):
    teaching = visible_teachings(request.user).filter(pk=pk).first()
    if not teaching:
        return fail("Kurs topilmadi.", 404)
    stats = course_stats(request.user, teaching)
    if not stats["graded"] or stats["percentage"] < 60:
        return fail("Sertifikat uchun kamida bitta baho va 60% o‘rtacha natija kerak.")
    certificate, _ = Certificate.objects.get_or_create(teaching=teaching, student=request.user,
                                                       defaults={"percentage": Decimal(str(stats["percentage"]))})
    return ok({"id": certificate.id})


@require_http_methods(["GET"])
@api_roles(User.Role.STUDENT)
def certificate_pdf(request, pk):
    item = Certificate.objects.filter(pk=pk, student=request.user).select_related("teaching__subject").first()
    if not item:
        return fail("Sertifikat topilmadi.", 404)
    stream = BytesIO()
    pdf = canvas.Canvas(stream, pagesize=(842, 595))
    pdf.setTitle("EduTrack Certificate")
    pdf.setStrokeColorRGB(.15, .3, .7)
    pdf.rect(25, 25, 792, 545, stroke=1, fill=0)
    pdf.setFont("Helvetica-Bold", 32)
    pdf.drawCentredString(421, 465, "EduTrack Certificate")
    pdf.setFont("Helvetica", 17)
    for y, text in [(390, item.student.display_name), (350, item.teaching.subject.name),
                    (310, f"Result: {item.percentage}%"), (265, f"Issued: {item.issued_at.date()}  |  No. {item.id}")]:
        pdf.drawCentredString(421, y, text)
    pdf.showPage()
    pdf.save()
    response = HttpResponse(stream.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="edutrack-certificate-{item.id}.pdf"'
    return response


@require_http_methods(["GET", "POST"])
@api_auth
def preferences(request):
    pref, _ = NotificationPreference.objects.get_or_create(user=request.user)
    if request.method == "POST":
        data = body_data(request)
        chat = str(data.get("telegram_chat_id", "")).strip()
        if chat and (len(chat) > 32 or not chat.lstrip("-").isdigit()):
            return fail("Telegram chat ID noto‘g‘ri.")
        if data.get("telegram_enabled") is True and not chat:
            return fail("Telegram chat ID kiriting.")
        if data.get("email_enabled") is True and not request.user.email:
            return fail("Avval profilga email kiriting.")
        pref.email_enabled = data.get("email_enabled") is True
        pref.telegram_enabled = data.get("telegram_enabled") is True
        pref.telegram_chat_id = chat
        pref.save()
    return ok({"email_enabled": pref.email_enabled, "telegram_enabled": pref.telegram_enabled, "telegram_chat_id": pref.telegram_chat_id})


@require_http_methods(["GET"])
@api_auth
def calendar(request):
    teachings = visible_teachings(request.user)
    events = []
    for row in ScheduleEntry.objects.filter(teaching_assignment__in=teachings).select_related("teaching_assignment__subject", "teaching_assignment__group"):
        events.append({"id": f"lesson-{row.id}", "kind": "lesson", "title": row.teaching_assignment.subject.name,
                       "group": row.teaching_assignment.group.name, "weekday": row.weekday,
                       "start": row.start_time.strftime("%H:%M"), "end": row.end_time.strftime("%H:%M")})
    for row in Assignment.objects.filter(teaching_assignment__in=teachings, is_published=True).select_related("teaching_assignment__group"):
        events.append({"id": f"task-{row.id}", "kind": "deadline", "title": row.title,
                       "group": row.teaching_assignment.group.name, "date": timezone.localtime(row.due_at).isoformat()})
    return ok(events)
