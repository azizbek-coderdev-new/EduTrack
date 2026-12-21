import csv
import html
import io
import json
import logging
import os
import hashlib
import hmac
import math
import reportlab
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path
from django.core.paginator import Paginator

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Avg, Count, F, FloatField, Prefetch, Q, Value, ExpressionWrapper
from django.db.models.functions import Cast, TruncMonth
from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.dateparse import parse_date, parse_datetime, parse_time
from django.views.decorators.csrf import ensure_csrf_cookie
from django.middleware.csrf import get_token
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import AuthRateLimit, User
from api.models import AuditEvent, OperationalAlert
from academics.models import (
    Announcement,
    AttendanceRecord,
    GroupMembership,
    Material,
    ScheduleEntry,
    StudyGroup,
    Subject,
    TeachingAssignment,
    UserNotification,
)
from assignments.models import Assignment, Submission
from config.upload_validation import ensure_upload
from config.operations import backup_probe, media_probe, scanner_probe

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

logger = logging.getLogger(__name__)


def ok(data=None, status=200, **extra):
    payload = {"ok": True, "data": data}
    payload.update(extra)
    return JsonResponse(payload, status=status)


def fail(message, status=400, errors=None):
    payload = {"ok": False, "message": message}
    if errors:
        payload["errors"] = errors
    return JsonResponse(payload, status=status)


def paginated_payload(request, queryset, serializer, *, default_page_size=25, max_page_size=100):
    """Return an optional paginated envelope, preserving legacy array responses.

    List APIs remain backward-compatible for existing clients that do not send
    ``page`` or ``page_size``. New clients can opt into bounded database slices.
    """
    if "page" not in request.GET and "page_size" not in request.GET:
        return None
    try:
        page = int(request.GET.get("page", "1"))
        page_size = int(request.GET.get("page_size", str(default_page_size)))
    except (TypeError, ValueError):
        raise ValueError("Sahifa raqami va hajmi butun son bo‘lishi kerak.")
    if page < 1 or page_size < 1 or page_size > max_page_size:
        raise ValueError(f"Sahifa kamida 1, sahifa hajmi esa 1–{max_page_size} oralig‘ida bo‘lishi kerak.")

    paginator = Paginator(queryset, page_size)
    page = min(page, max(1, paginator.num_pages))
    page_obj = paginator.page(page)
    return {
        "items": [serializer(item) for item in page_obj.object_list],
        "pagination": {
            "count": paginator.count,
            "page": page,
            "page_size": page_size,
            "pages": max(1, paginator.num_pages),
            "has_previous": page_obj.has_previous(),
            "has_next": page_obj.has_next(),
        },
    }


def body_data(request):
    if request.content_type and request.content_type.startswith("multipart/"):
        return request.POST
    if request.content_type == "application/x-www-form-urlencoded":
        return request.POST
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    # API endpoints expect an object. Lists, strings and scalar JSON values
    # must become a normal validation error instead of causing AttributeError.
    return payload if isinstance(payload, dict) else {}


def email_is_in_use(email, *, exclude_user_id=None):
    normalized = str(email or "").strip().lower()
    if not normalized:
        return False
    queryset = User.objects.filter(email__iexact=normalized).exclude(email="")
    if exclude_user_id is not None:
        queryset = queryset.exclude(pk=exclude_user_id)
    return queryset.exists()


def api_auth(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return fail("Tizimga kirish talab qilinadi.", 401)
        if not request.user.is_active:
            logout(request)
            return fail("Hisobingiz faolsizlantirilgan.", 403)
        return view(request, *args, **kwargs)
    return wrapped


def api_roles(*roles):
    def decorator(view):
        @api_auth
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.user.role not in roles:
                return fail("Bu amal uchun ruxsatingiz yo‘q.", 403)
            return view(request, *args, **kwargs)
        return wrapped
    return decorator


def student_summary_data(user):
    """Return the minimum student identity needed by teachers for class work."""
    return {
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.display_name,
    }


def user_data(user):
    return {
        "id": user.id,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.display_name,
        "email": user.email,
        "role": user.role,
        "role_label": user.get_role_display(),
        "phone": user.phone,
    }


def teaching_data(teaching):
    return {
        "id": teaching.id,
        "group": {"id": teaching.group_id, "name": teaching.group.name, "code": teaching.group.code},
        "subject": {"id": teaching.subject_id, "name": teaching.subject.name, "code": teaching.subject.code, "color": teaching.subject.color},
        "teacher": {"id": teaching.teacher_id, "name": teaching.teacher.display_name},
    }


def assignment_data(item, user=None):
    submission = None
    if user and user.role == User.Role.STUDENT:
        if hasattr(item, "current_user_submissions"):
            prefetched = item.current_user_submissions
            submission = prefetched[0] if prefetched else None
        else:
            submission = Submission.objects.filter(assignment=item, student=user).first()
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "due_at": item.due_at.isoformat(),
        "max_score": item.max_score,
        "is_published": item.is_published,
        "created_at": item.created_at.isoformat(),
        "has_attachment": bool(item.attachment),
        "attachment_scan_status": item.scan_status if item.attachment else None,
        "attachment_url": f"/assignments/{item.id}/attachment/" if item.attachment and item.scan_status == "CLEAN" else None,
        "teaching": teaching_data(item.teaching_assignment),
        "submission": submission_data(submission) if submission else None,
    }


def submission_data(item):
    return {
        "id": item.id,
        "assignment_id": item.assignment_id,
        "assignment_title": item.assignment.title,
        "student": student_summary_data(item.student),
        "answer_text": item.answer_text,
        "has_attachment": bool(item.attachment),
        "attachment_scan_status": item.scan_status if item.attachment else None,
        "attachment_url": f"/assignments/submissions/{item.id}/attachment/" if item.attachment and item.scan_status == "CLEAN" else None,
        "submitted_at": item.submitted_at.isoformat(),
        "status": item.status,
        "status_label": item.get_status_display(),
        "score": float(item.score) if item.score is not None else None,
        "max_score": item.assignment.max_score,
        "feedback": item.feedback,
        "graded_at": item.graded_at.isoformat() if item.graded_at else None,
        "subject": item.assignment.teaching_assignment.subject.name,
        "group": item.assignment.teaching_assignment.group.name,
    }


def average_percentage(submissions):
    """Calculate the mean grade percentage in SQL, without loading every grade.

    Casting both operands to floating point avoids integer division on SQLite
    and PostgreSQL. AVG ignores NULL scores, matching the former Python logic.
    """
    percentage = ExpressionWrapper(
        Cast(F("score"), FloatField()) * Value(100.0)
        / Cast(F("assignment__max_score"), FloatField()),
        output_field=FloatField(),
    )
    average = submissions.aggregate(value=Avg(percentage))["value"]
    return round(average, 1) if average is not None else None


def create_notifications(users, *, actor, kind, title, body="", link=""):
    """Create in-app notifications without notifying the actor themselves."""
    rows = []
    seen = set()
    for recipient in users:
        if not recipient or recipient.pk == actor.pk or recipient.pk in seen or not recipient.is_active:
            continue
        seen.add(recipient.pk)
        rows.append(UserNotification(
            recipient=recipient, actor=actor, kind=kind, title=title,
            body=body[:500], link=link[:250],
        ))
    if rows:
        created = UserNotification.objects.bulk_create(rows)
        from learning.delivery import enqueue_deliveries
        enqueue_deliveries(created)


def attendance_data(item):
    return {
        "id": item.id,
        "date": item.date.isoformat(),
        "status": item.status,
        "status_label": item.get_status_display(),
        "note": item.note,
        "student": student_summary_data(item.student),
        "teaching": teaching_data(item.teaching_assignment),
        "marked_by": item.marked_by.display_name,
        "updated_at": item.updated_at.isoformat(),
    }


def notification_data(item):
    return {
        "id": item.id,
        "kind": item.kind,
        "title": item.title,
        "body": item.body,
        "link": item.link,
        "is_read": item.read_at is not None,
        "read_at": item.read_at.isoformat() if item.read_at else None,
        "created_at": item.created_at.isoformat(),
        "actor": item.actor.display_name if item.actor else "EduTrack",
    }


LOGIN_IDENTITY_LIMIT = 8
LOGIN_IP_LIMIT = 24
LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_BLOCK = timedelta(minutes=15)
RESET_IDENTITY_LIMIT = 3
RESET_IP_LIMIT = 10
RESET_WINDOW = timedelta(hours=1)
RESET_BLOCK = timedelta(hours=1)
REGISTER_IDENTITY_LIMIT = 5
REGISTER_IP_LIMIT = 20
REGISTER_WINDOW = timedelta(hours=1)
REGISTER_BLOCK = timedelta(hours=1)


def _auth_rate_limit_keys(request, scope, identity):
    """Create privacy-preserving per-IP and per-identity bucket keys."""
    remote_addr = request.META.get("REMOTE_ADDR", "unknown") or "unknown"
    secret = settings.SECRET_KEY.encode("utf-8")
    identity = str(identity or "").strip().casefold()
    def digest(value):
        return hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()
    return (
        digest(f"{scope}|ip|{remote_addr}"),
        digest(f"{scope}|identity|{remote_addr}|{identity}"),
    )


def _auth_rate_limit_retry_after(key, now=None):
    now = now or timezone.now()
    bucket = AuthRateLimit.objects.filter(key=key).only("blocked_until").first()
    if not bucket or not bucket.blocked_until or bucket.blocked_until <= now:
        return 0
    return max(1, math.ceil((bucket.blocked_until - now).total_seconds()))


def _record_auth_failure(key, *, limit, window, block, now=None):
    now = now or timezone.now()
    with transaction.atomic():
        bucket, _created = AuthRateLimit.objects.select_for_update().get_or_create(
            key=key,
            defaults={"attempts": 0, "window_started_at": now},
        )
        if now - bucket.window_started_at >= window:
            bucket.attempts = 0
            bucket.window_started_at = now
            bucket.blocked_until = None
        bucket.attempts += 1
        if bucket.attempts >= limit:
            bucket.blocked_until = now + block
        bucket.save(update_fields=["attempts", "window_started_at", "blocked_until", "updated_at"])


def _auth_rate_limit_response(keys):
    retry_after = max((_auth_rate_limit_retry_after(key) for key in keys), default=0)
    if not retry_after:
        return None
    response = fail("Juda ko‘p urinish bajarildi. Birozdan keyin qayta urinib ko‘ring.", 429)
    response["Retry-After"] = str(retry_after)
    return response


def _record_auth_failures(keys, *, ip_limit, identity_limit, window, block):
    _record_auth_failure(keys[0], limit=ip_limit, window=window, block=block)
    _record_auth_failure(keys[1], limit=identity_limit, window=window, block=block)


@require_GET
def health(request):
    """Minimal readiness probe; never reveal database connection details."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        logger.exception("EduTrack readiness probe failed: database unavailable")
        response = fail("Servis vaqtincha mavjud emas.", 503)
    else:
        response = ok({"status": "ok", "database": "ok"})
    response["Cache-Control"] = "no-store, max-age=0"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
def health_live(request):
    """Liveness probe: confirms the Django process can answer without DB work."""
    response = ok({"status": "alive"})
    response["Cache-Control"] = "no-store, max-age=0"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
@api_roles(User.Role.ADMIN)
def admin_operations(request):
    """Admin-only operational snapshot; does not expose hosts, paths or secrets."""
    database_ok = False
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            database_ok = bool(cursor.fetchone())
    except DatabaseError:
        logger.exception("admin_operations_database_probe_failed", extra={"event": "operations_probe_failed"})

    media = media_probe()
    scanner = scanner_probe()
    backups = backup_probe()
    if (
        backups.get("latest_backup_age_hours") is not None
        and backups.get("status") == "ok"
        and backups["latest_backup_age_hours"] > int(settings.OPS_BACKUP_MAX_AGE_HOURS)
    ):
        backups = {**backups, "status": "stale", "ok": False}
    if not database_ok:
        return ok({
            "status": "degraded",
            "checks": {"database": "unavailable", "media_storage": media, "malware_scanner": scanner, "backup_storage": backups},
            "uploads": {"pending": 0, "error": 0, "infected": 0, "clean": 0},
            "mutating_api_last_24h": {"total": 0, "http_5xx": 0},
            "active_alerts": [],
        })
    scan_models = (Material, Assignment, Submission)
    uploads = {"pending": 0, "error": 0, "infected": 0, "clean": 0}
    for model in scan_models:
        for status in uploads:
            uploads[status] += model.objects.filter(scan_status=status.upper()).count()

    since = timezone.now() - timedelta(hours=24)
    audit = AuditEvent.objects.filter(created_at__gte=since).aggregate(
        total=Count("id"), failures=Count("id", filter=Q(status_code__gte=500))
    )
    active_alerts = list(OperationalAlert.objects.filter(resolved_at__isnull=True).order_by("key").values(
        "key", "first_seen_at", "last_seen_at", "consecutive_failures", "details"
    )[:50])
    healthy = database_ok and media["ok"] and scanner["ok"] and backups["ok"]
    payload = {
        "status": "healthy" if healthy else "degraded",
        "checks": {
            "database": "ok" if database_ok else "unavailable",
            "media_storage": media,
            "malware_scanner": scanner,
            "backup_storage": backups,
        },
        "uploads": uploads,
        "mutating_api_last_24h": {"total": audit["total"] or 0, "http_5xx": audit["failures"] or 0},
        "active_alerts": [{
            "key": item["key"],
            "first_seen_at": item["first_seen_at"].isoformat(),
            "last_seen_at": item["last_seen_at"].isoformat(),
            "consecutive_failures": item["consecutive_failures"],
            "details": item["details"],
        } for item in active_alerts],
    }
    return ok(payload)


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    return ok({"csrf": get_token(request)})


@require_GET
def auth_me(request):
    if not request.user.is_authenticated or not request.user.is_active:
        if request.user.is_authenticated:
            logout(request)
        return ok({"authenticated": False, "user": None})
    return ok({"authenticated": True, "user": user_data(request.user)})


@require_POST
def auth_login(request):
    data = body_data(request)
    username = str(data.get("username", "")).strip()
    password_value = data.get("password", "")
    password = password_value if isinstance(password_value, str) else ""
    if not username or not password:
        return fail("Login va parolni kiriting.")
    if len(username) > 150 or len(password) > 256:
        return fail("Login yoki parol ruxsat etilgan uzunlikdan oshdi.")

    rate_keys = _auth_rate_limit_keys(request, "login", username)
    limited = _auth_rate_limit_response(rate_keys)
    if limited:
        return limited

    user = authenticate(request, username=username, password=password)
    if user is None:
        _record_auth_failures(
            rate_keys, ip_limit=LOGIN_IP_LIMIT, identity_limit=LOGIN_IDENTITY_LIMIT,
            window=LOGIN_WINDOW, block=LOGIN_BLOCK,
        )
        return fail("Login yoki parol noto‘g‘ri.", 400)
    if not user.is_active:
        return fail("Hisobingiz faolsizlantirilgan.", 403)

    # A successful login resets only the identity bucket. The shared IP bucket
    # remains in place so success for one account cannot erase other failures.
    AuthRateLimit.objects.filter(key=rate_keys[1]).delete()
    login(request, user)
    return ok({"user": user_data(user)})


@require_POST
def auth_logout(request):
    logout(request)
    return ok({"logged_out": True})


@require_POST
def auth_register(request):
    data = body_data(request)
    registration_identity = str(data.get("username") or data.get("email") or "anonymous").strip()
    rate_keys = _auth_rate_limit_keys(request, "registration", registration_identity)
    limited = _auth_rate_limit_response(rate_keys)
    if limited:
        return limited
    _record_auth_failures(
        rate_keys, ip_limit=REGISTER_IP_LIMIT, identity_limit=REGISTER_IDENTITY_LIMIT,
        window=REGISTER_WINDOW, block=REGISTER_BLOCK,
    )

    required = ["username", "first_name", "last_name", "email", "password", "password_confirm"]
    missing = [key for key in required if not str(data.get(key, "")).strip()]
    if missing:
        return fail("Barcha maydonlarni to‘ldiring.", errors={key: "Majburiy maydon." for key in missing})
    password = data.get("password")
    password_confirm = data.get("password_confirm")
    if not isinstance(password, str) or not isinstance(password_confirm, str):
        return fail("Parol matn ko‘rinishida bo‘lishi kerak.")
    if len(password) > 256:
        return fail("Parol 256 belgidan oshmasligi kerak.")
    if password != password_confirm:
        return fail("Parollar bir-biriga mos emas.")
    user = User(
        username=str(data["username"]).strip(),
        first_name=str(data["first_name"]).strip(),
        last_name=str(data["last_name"]).strip(),
        email=str(data["email"]).strip().lower(),
        role=User.Role.STUDENT,
    )
    if email_is_in_use(user.email):
        return fail("Bu elektron pochta boshqa hisobga biriktirilgan.", errors={"email": "Email band."})
    try:
        validate_password(password, user)
        user.full_clean(exclude=["password", "last_login", "groups", "user_permissions"])
        user.set_password(password)
        with transaction.atomic():
            user.save()
    except ValidationError as exc:
        return fail("Ro‘yxatdan o‘tish ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"password": list(exc.messages)})
    except IntegrityError:
        return fail("Bu login yoki email allaqachon mavjud.")
    login(request, user)
    return ok({"user": user_data(user)}, status=201)


@require_GET
@api_auth
def dashboard(request):
    user = request.user
    if user.role == User.Role.ADMIN:
        data = {
            "students": User.objects.filter(role=User.Role.STUDENT, is_active=True).count(),
            "teachers": User.objects.filter(role=User.Role.TEACHER, is_active=True).count(),
            "groups": StudyGroup.objects.count(),
            "subjects": Subject.objects.count(),
            "assignments": Assignment.objects.count(),
            "pending_submissions": Submission.objects.filter(status=Submission.Status.SUBMITTED).count(),
            "recent_assignments": [assignment_data(item) for item in Assignment.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher")[:5]],
        }
    elif user.role == User.Role.TEACHER:
        teaching = TeachingAssignment.objects.filter(teacher=user)
        assignments = Assignment.objects.filter(teaching_assignment__teacher=user)
        data = {
            "groups": teaching.values("group_id").distinct().count(),
            "subjects": teaching.values("subject_id").distinct().count(),
            "students": GroupMembership.objects.filter(group_id__in=teaching.values("group_id")).values("student_id").distinct().count(),
            "assignments": assignments.count(),
            "pending_submissions": Submission.objects.filter(assignment__in=assignments, status=Submission.Status.SUBMITTED).count(),
            "recent_assignments": [assignment_data(item) for item in assignments.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher")[:5]],
        }
    else:
        group_ids = GroupMembership.objects.filter(student=user).values_list("group_id", flat=True)
        assignments = Assignment.objects.filter(teaching_assignment__group_id__in=group_ids, is_published=True)
        submissions = Submission.objects.filter(student=user)
        graded = submissions.filter(status=Submission.Status.GRADED)
        average = average_percentage(graded)
        data = {
            "courses": TeachingAssignment.objects.filter(group_id__in=group_ids).values("subject_id").distinct().count(),
            "assignments": assignments.count(),
            "pending": assignments.exclude(submissions__student=user).count() + submissions.filter(status=Submission.Status.SUBMITTED).count(),
            "graded": graded.count(),
            "average_score": average,
            "upcoming": [assignment_data(item, user) for item in assignments.filter(due_at__gte=timezone.now()).select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher").order_by("due_at")[:5]],
            "announcements": announcement_list(user, limit=5),
        }
    data["unread_notifications"] = UserNotification.objects.filter(
        recipient=user, read_at__isnull=True
    ).count()
    return ok(data)


def visible_teachings(user):
    qs = TeachingAssignment.objects.select_related("group", "subject", "teacher")
    if user.role == User.Role.STUDENT:
        group_ids = GroupMembership.objects.filter(student=user).values_list("group_id", flat=True)
        qs = qs.filter(group_id__in=group_ids)
    elif user.role == User.Role.TEACHER:
        qs = qs.filter(teacher=user)
    return qs.distinct()


@require_GET
@api_auth
def courses(request):
    return ok([teaching_data(item) for item in visible_teachings(request.user)])


@require_http_methods(["GET", "POST"])
@api_auth
def assignments(request):
    user = request.user
    if request.method == "GET":
        qs = Assignment.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher")
        if user.role == User.Role.STUDENT:
            group_ids = GroupMembership.objects.filter(student=user).values_list("group_id", flat=True)
            qs = qs.filter(teaching_assignment__group_id__in=group_ids, is_published=True).prefetch_related(
                Prefetch(
                    "submissions",
                    queryset=Submission.objects.filter(student=user).select_related(
                        "student", "assignment__teaching_assignment__group",
                        "assignment__teaching_assignment__subject",
                    ),
                    to_attr="current_user_submissions",
                )
            )
        elif user.role == User.Role.TEACHER:
            qs = qs.filter(teaching_assignment__teacher=user)
        search = request.GET.get("q", "").strip()[:100]
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(teaching_assignment__subject__name__icontains=search)
                | Q(teaching_assignment__group__name__icontains=search)
            )
        qs = qs.order_by("due_at", "-created_at", "-pk")
        try:
            page_data = paginated_payload(request, qs, lambda item: assignment_data(item, user))
        except ValueError as exc:
            return fail(str(exc))
        if page_data is not None:
            return ok(page_data)
        return ok([assignment_data(item, user) for item in qs])

    if user.role not in [User.Role.TEACHER, User.Role.ADMIN]:
        return fail("Faqat o‘qituvchi topshiriq yarata oladi.", 403)
    data = body_data(request)
    upload = request.FILES.get("attachment")
    upload_error = ensure_upload(upload)
    if upload_error:
        return fail(upload_error)
    try:
        teaching = TeachingAssignment.objects.select_related("group", "subject", "teacher").get(pk=int(data.get("teaching_assignment")))
    except (TeachingAssignment.DoesNotExist, TypeError, ValueError):
        return fail("Guruh va fan biriktiruvini tanlang.")
    if user.role == User.Role.TEACHER and teaching.teacher_id != user.id:
        return fail("Bu guruhga topshiriq yaratish huquqingiz yo‘q.", 403)
    due_at = parse_datetime(str(data.get("due_at", "")))
    if not due_at:
        return fail("Topshirish muddatini to‘g‘ri kiriting.")
    if timezone.is_naive(due_at):
        due_at = timezone.make_aware(due_at, timezone.get_current_timezone())
    title = str(data.get("title", "")).strip()
    description = str(data.get("description", "")).strip()
    raw_max_score = data.get("max_score", 100)
    if isinstance(raw_max_score, bool) or not str(raw_max_score).strip().isdigit():
        return fail("Maksimal ball butun musbat son bo‘lishi kerak.")
    max_score = int(raw_max_score)
    if not title or not description or max_score < 1 or max_score > 10000:
        return fail("Sarlavha, tavsif va to‘g‘ri maksimal ball kiriting.")
    item = Assignment(
        teaching_assignment=teaching,
        title=title,
        description=description,
        due_at=due_at,
        max_score=max_score,
        created_by=user,
        is_published=str(data.get("is_published", "true")).lower() not in ("false", "0", "off"),
    )
    if upload:
        item.attachment = upload
    try:
        item.full_clean()
        item.save()
    except ValidationError as exc:
        return fail("Topshiriq ma'lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    if item.is_published:
        recipients = User.objects.filter(
            group_memberships__group=teaching.group, role=User.Role.STUDENT, is_active=True
        ).distinct()
        create_notifications(
            recipients, actor=user, kind=UserNotification.Kind.ASSIGNMENT,
            title="Yangi topshiriq", body=f"{teaching.subject.name}: {item.title}",
            link="/assignments",
        )
    return ok(assignment_data(item), status=201)


@require_POST
@api_roles(User.Role.STUDENT)
def assignment_submit(request, pk):
    assignment = Assignment.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher").filter(pk=pk, is_published=True).first()
    if not assignment:
        return fail("Topshiriq topilmadi.", 404)
    if not GroupMembership.objects.filter(student=request.user, group=assignment.teaching_assignment.group).exists():
        return fail("Bu topshiriq sizning guruhingizga tegishli emas.", 403)
    if timezone.now() > assignment.due_at:
        return fail("Topshirish muddati tugagan.")
    submission = Submission.objects.filter(assignment=assignment, student=request.user).first()
    if submission and submission.status == Submission.Status.GRADED:
        return fail("Baholangan ishni qayta yuborib bo‘lmaydi.")
    data = body_data(request)
    answer_text = str(data.get("answer_text", "")).strip()
    upload = request.FILES.get("attachment")
    upload_error = ensure_upload(upload)
    if upload_error:
        return fail(upload_error)
    if not answer_text and not upload and not (submission and submission.attachment):
        return fail("Javob matni yoki fayl biriktiring.")
    if submission is None:
        submission = Submission(assignment=assignment, student=request.user)
    submission.answer_text = answer_text
    if upload:
        submission.attachment = upload
    submission.status = Submission.Status.SUBMITTED
    submission.score = None
    submission.feedback = ""
    submission.graded_by = None
    submission.graded_at = None
    try:
        submission.full_clean()
        submission.save()
    except ValidationError as exc:
        return fail("Yuborilgan javobni tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    return ok(submission_data(submission), status=201)


@require_GET
@api_roles(User.Role.TEACHER, User.Role.ADMIN)
def teacher_submissions(request):
    qs = Submission.objects.select_related(
        "student", "assignment", "assignment__teaching_assignment__group", "assignment__teaching_assignment__subject"
    )
    if request.user.role == User.Role.TEACHER:
        qs = qs.filter(assignment__teaching_assignment__teacher=request.user)
    status = request.GET.get("status")
    if status in [Submission.Status.SUBMITTED, Submission.Status.GRADED]:
        qs = qs.filter(status=status)
    search = request.GET.get("q", "").strip()[:100]
    if search:
        qs = qs.filter(
            Q(student__username__icontains=search)
            | Q(student__first_name__icontains=search)
            | Q(student__last_name__icontains=search)
            | Q(assignment__title__icontains=search)
            | Q(assignment__teaching_assignment__subject__name__icontains=search)
            | Q(assignment__teaching_assignment__group__name__icontains=search)
        )
    qs = qs.order_by("-submitted_at", "-pk")
    try:
        page_data = paginated_payload(request, qs, submission_data)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok(page_data)
    return ok([submission_data(item) for item in qs])


@require_POST
@api_roles(User.Role.TEACHER, User.Role.ADMIN)
def grade_submission(request, pk):
    item = Submission.objects.select_related("assignment__teaching_assignment", "student", "assignment__teaching_assignment__subject", "assignment__teaching_assignment__group").filter(pk=pk).first()
    if not item:
        return fail("Yuborilgan ish topilmadi.", 404)
    if request.user.role == User.Role.TEACHER and item.assignment.teaching_assignment.teacher_id != request.user.id:
        return fail("Bu ishni baholash huquqingiz yo‘q.", 403)
    data = body_data(request)
    score_text = str(data.get("score", "")).strip()
    if not score_text or len(score_text) > 32:
        return fail("Ballni 0 va 2 kasr xonasi oralig‘ida kiriting.")
    try:
        score = Decimal(score_text)
    except (InvalidOperation, TypeError, ValueError):
        return fail("Ballni son ko‘rinishida kiriting.")
    # Decimal('NaN') is valid syntax but cannot be ordered against numbers.
    # Reject non-finite values before any comparisons to avoid HTTP 500 errors.
    if not score.is_finite():
        return fail("Ball chekli son bo‘lishi kerak.")
    if score.as_tuple().exponent < -2:
        return fail("Ball ko‘pi bilan 2 ta kasr xonasiga ega bo‘lishi mumkin.")
    if score < 0 or score > Decimal(item.assignment.max_score):
        return fail(f"Ball 0 va {item.assignment.max_score} oralig‘ida bo‘lishi kerak.")
    item.score = score
    item.feedback = str(data.get("feedback", "")).strip()
    item.status = Submission.Status.GRADED
    item.graded_by = request.user
    item.graded_at = timezone.now()
    item.save(update_fields=["score", "feedback", "status", "graded_by", "graded_at"])
    create_notifications(
        [item.student], actor=request.user, kind=UserNotification.Kind.GRADE,
        title="Topshiriq baholandi",
        body=f"{item.assignment.title}: {item.score}/{item.assignment.max_score} ball.",
        link="/grades",
    )
    return ok(submission_data(item))


@require_GET
@api_roles(User.Role.STUDENT)
def grades(request):
    qs = Submission.objects.filter(student=request.user, status=Submission.Status.GRADED).select_related(
        "assignment", "student", "assignment__teaching_assignment__subject", "assignment__teaching_assignment__group"
    )
    average = average_percentage(qs)
    qs = qs.order_by("-graded_at", "-pk")
    try:
        page_data = paginated_payload(request, qs, submission_data)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok({"average": average, **page_data})
    return ok({"average": average, "items": [submission_data(item) for item in qs]})


@require_GET
@api_auth
def schedule(request):
    qs = ScheduleEntry.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher")
    if request.user.role == User.Role.STUDENT:
        group_ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
        qs = qs.filter(teaching_assignment__group_id__in=group_ids)
    elif request.user.role == User.Role.TEACHER:
        qs = qs.filter(teaching_assignment__teacher=request.user)
    result = [{
        "id": item.id,
        "weekday": item.weekday,
        "weekday_label": item.get_weekday_display(),
        "start_time": item.start_time.strftime("%H:%M"),
        "end_time": item.end_time.strftime("%H:%M"),
        "room": item.room,
        "teaching": teaching_data(item.teaching_assignment),
    } for item in qs]
    return ok(result)


@require_http_methods(["GET", "POST"])
@api_auth
def materials(request):
    if request.method == "GET":
        qs = Material.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher", "uploaded_by")
        if request.user.role == User.Role.STUDENT:
            ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
            qs = qs.filter(teaching_assignment__group_id__in=ids)
        elif request.user.role == User.Role.TEACHER:
            qs = qs.filter(teaching_assignment__teacher=request.user)
        search = request.GET.get("q", "").strip()[:100]
        if search:
            qs = qs.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(teaching_assignment__subject__name__icontains=search)
                | Q(teaching_assignment__group__name__icontains=search)
            )
        qs = qs.order_by("-created_at", "-pk")
        serialize = lambda item: {
            "id": item.id,
            "title": item.title,
            "description": item.description,
            "subject": item.teaching_assignment.subject.name,
            "group": item.teaching_assignment.group.name,
            "uploaded_by": item.uploaded_by.display_name,
            "created_at": item.created_at.isoformat(),
            "scan_status": item.scan_status,
            "scan_status_label": item.get_scan_status_display(),
            "download_url": f"/academics/materials/{item.id}/download/" if item.scan_status == "CLEAN" else None,
        }
        try:
            page_data = paginated_payload(request, qs, serialize)
        except ValueError as exc:
            return fail(str(exc))
        if page_data is not None:
            return ok(page_data)
        return ok([serialize(item) for item in qs])

    if request.user.role not in [User.Role.TEACHER, User.Role.ADMIN]:
        return fail("Material yuklash huquqingiz yo‘q.", 403)
    data = body_data(request)
    upload = request.FILES.get("file")
    upload_error = ensure_upload(upload)
    if upload_error:
        return fail(upload_error)
    if not upload:
        return fail("Material faylini tanlang.")
    try:
        teaching = TeachingAssignment.objects.select_related("group", "subject", "teacher").get(pk=int(data.get("teaching_assignment")))
    except (TeachingAssignment.DoesNotExist, TypeError, ValueError):
        return fail("Guruh va fan biriktiruvini tanlang.")
    if request.user.role == User.Role.TEACHER and teaching.teacher_id != request.user.id:
        return fail("Bu guruhga material yuklash huquqingiz yo‘q.", 403)
    title = str(data.get("title", "")).strip()
    if not title:
        return fail("Material nomini kiriting.")
    item = Material(title=title, description=str(data.get("description", "")).strip(), teaching_assignment=teaching, file=upload, uploaded_by=request.user)
    try:
        item.full_clean()
        item.save()
    except ValidationError as exc:
        return fail("Material ma'lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    return ok({"id": item.id, "title": item.title, "scan_status": item.scan_status, "scan_status_label": item.get_scan_status_display()}, status=201)


def announcement_queryset(user):
    qs = Announcement.objects.select_related("author", "group")
    if user.role == User.Role.STUDENT:
        ids = GroupMembership.objects.filter(student=user).values_list("group_id", flat=True)
        qs = qs.filter(Q(group__isnull=True) | Q(group_id__in=ids))
    elif user.role == User.Role.TEACHER:
        ids = TeachingAssignment.objects.filter(teacher=user).values_list("group_id", flat=True)
        qs = qs.filter(Q(group__isnull=True) | Q(group_id__in=ids))
    return qs.order_by("-created_at", "-pk")


def announcement_data(item):
    return {
        "id": item.id,
        "title": item.title,
        "body": item.body,
        "author": item.author.display_name,
        "group": item.group.name if item.group else "Barcha foydalanuvchilar",
        "created_at": item.created_at.isoformat(),
    }


def announcement_list(user, limit=None):
    qs = announcement_queryset(user)
    if limit:
        qs = qs[:limit]
    return [announcement_data(item) for item in qs]


@require_http_methods(["GET", "POST"])
@api_auth
def announcements(request):
    if request.method == "GET":
        qs = announcement_queryset(request.user)
        search = request.GET.get("q", "").strip()[:100]
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(body__icontains=search) | Q(group__name__icontains=search))
        try:
            page_data = paginated_payload(request, qs, announcement_data)
        except ValueError as exc:
            return fail(str(exc))
        if page_data is not None:
            return ok(page_data)
        return ok(announcement_list(request.user))
    if request.user.role not in [User.Role.TEACHER, User.Role.ADMIN]:
        return fail("E'lon yaratish huquqingiz yo‘q.", 403)
    data = body_data(request)
    title = str(data.get("title", "")).strip()
    body = str(data.get("body", "")).strip()
    group_id = data.get("group") or None
    if not title or not body:
        return fail("E'lon sarlavhasi va matnini kiriting.")
    group = None
    if group_id:
        try:
            group = StudyGroup.objects.get(pk=int(group_id))
        except (StudyGroup.DoesNotExist, TypeError, ValueError):
            return fail("Guruh topilmadi.")
    if request.user.role == User.Role.TEACHER:
        if not group or not TeachingAssignment.objects.filter(teacher=request.user, group=group).exists():
            return fail("O‘qituvchi faqat o‘z guruhiga e'lon joylay oladi.", 403)
    item = Announcement(title=title, body=body, group=group, author=request.user)
    try:
        item.full_clean()
        with transaction.atomic():
            item.save()
    except ValidationError as exc:
        return fail("E’lon ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    if group:
        recipients = User.objects.filter(
            group_memberships__group=group, is_active=True
        ).distinct()
    else:
        recipients = User.objects.filter(is_active=True)
    create_notifications(
        recipients, actor=request.user, kind=UserNotification.Kind.ANNOUNCEMENT,
        title="Yangi e’lon", body=title, link="/announcements",
    )
    return ok({"id": item.id, "title": item.title}, status=201)


@require_GET
@api_roles(User.Role.ADMIN)
def admin_audit_events(request):
    """Paginated admin-only view of metadata for mutating API requests."""
    try:
        page = int(request.GET.get("page", "1"))
        page_size = int(request.GET.get("page_size", "25"))
    except (TypeError, ValueError):
        return fail("Sahifa raqami va sahifa hajmi butun son bo‘lishi kerak.")
    if page < 1 or page_size < 1 or page_size > 100:
        return fail("Sahifa kamida 1, sahifa hajmi esa 1–100 oralig‘ida bo‘lishi kerak.")

    qs = AuditEvent.objects.select_related("actor").order_by("-created_at", "-id")
    method = request.GET.get("method", "").strip().upper()
    if method:
        if method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return fail("Audit filtri uchun HTTP metodi noto‘g‘ri.")
        qs = qs.filter(method=method)
    status_text = request.GET.get("status", "").strip()
    if status_text:
        try:
            status_code = int(status_text)
        except ValueError:
            return fail("HTTP status kodi son bo‘lishi kerak.")
        if status_code < 100 or status_code > 599:
            return fail("HTTP status kodi 100–599 oralig‘ida bo‘lishi kerak.")
        qs = qs.filter(status_code=status_code)
    search = request.GET.get("q", "").strip()[:100]
    if search:
        qs = qs.filter(Q(path__icontains=search) | Q(actor__username__icontains=search))

    total = qs.count()
    pages = max(1, math.ceil(total / page_size))
    if page > pages:
        page = pages
    start = (page - 1) * page_size
    items = qs[start:start + page_size]
    return ok({
        "items": [{
            "id": item.id,
            "request_id": str(item.request_id),
            "actor": item.actor.display_name if item.actor else "Noma’lum / tizim",
            "username": item.actor.username if item.actor else None,
            "method": item.method,
            "path": item.path,
            "status_code": item.status_code,
            "created_at": item.created_at.isoformat(),
        } for item in items],
        "pagination": {
            "count": total, "page": page, "page_size": page_size, "pages": pages,
            "has_previous": page > 1, "has_next": page < pages,
        },
    })


@require_GET
@api_roles(User.Role.ADMIN)
def admin_users(request):
    qs = User.objects.all().order_by("role", "last_name", "first_name")
    search = request.GET.get("q", "").strip()[:100]
    if search:
        qs = qs.filter(
            Q(username__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
        )
    role = request.GET.get("role", "").upper()
    if role in User.Role.values:
        qs = qs.filter(role=role)
    active = request.GET.get("active", "").lower()
    if active in {"true", "1", "false", "0"}:
        qs = qs.filter(is_active=active in {"true", "1"})
    qs = qs.order_by("role", "last_name", "first_name", "pk")
    serialize = lambda item: user_data(item) | {
        "is_active": item.is_active,
        "is_superuser": item.is_superuser,
        "date_joined": item.date_joined.isoformat(),
    }
    try:
        page_data = paginated_payload(request, qs, serialize)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok(page_data)
    return ok([serialize(item) for item in qs])


@require_POST
@api_roles(User.Role.ADMIN)
def admin_create_user(request):
    data = body_data(request)
    role = str(data.get("role", User.Role.STUDENT))
    if role not in [User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN]:
        return fail("Noto‘g‘ri foydalanuvchi roli.")
    username = str(data.get("username", "")).strip()
    password_value = data.get("password", "")
    password = password_value if isinstance(password_value, str) else ""
    if not username or not password:
        return fail("Login va parol majburiy.")
    if len(username) > 150 or len(password) > 256:
        return fail("Login yoki parol ruxsat etilgan uzunlikdan oshdi.")
    user = User(
        username=username,
        first_name=str(data.get("first_name", "")).strip(),
        last_name=str(data.get("last_name", "")).strip(),
        email=str(data.get("email", "")).strip().lower(),
        phone=str(data.get("phone", "")).strip(),
        role=role,
    )
    if email_is_in_use(user.email):
        return fail("Bu elektron pochta boshqa hisobga biriktirilgan.", errors={"email": "Email band."})
    try:
        validate_password(password, user)
        user.full_clean(exclude=["password", "last_login", "groups", "user_permissions"])
        user.set_password(password)
        with transaction.atomic():
            user.save()
    except ValidationError as exc:
        return fail("Foydalanuvchi ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"password": list(exc.messages)})
    except IntegrityError:
        return fail("Bu login yoki email allaqachon mavjud.")
    return ok(user_data(user), status=201)


@require_http_methods(["PATCH", "PUT"])
@api_roles(User.Role.ADMIN)
def admin_update_user(request, pk):
    target = User.objects.filter(pk=pk).first()
    if not target:
        return fail("Foydalanuvchi topilmadi.", 404)
    if target.is_superuser:
        return fail("Asosiy superuser hisobini ushbu paneldan o‘zgartirib bo‘lmaydi.", 403)

    data = body_data(request)
    allowed = {"first_name", "last_name", "email", "phone", "role", "is_active"}
    if not any(key in data for key in allowed):
        return fail("O‘zgartirish uchun maydon yuboring.")

    next_role = str(data.get("role", target.role)).upper()
    if next_role not in User.Role.values:
        return fail("Foydalanuvchi roli noto‘g‘ri.")
    if next_role != target.role:
        has_academic_history = any([
            target.group_memberships.exists(),
            target.submissions.exists(),
            target.attendance_records.exists(),
            target.teaching_assignments.exists(),
            target.created_assignments.exists(),
            target.marked_attendance.exists(),
            target.uploaded_materials.exists(),
            target.graded_submissions.exists(),
            target.announcements.exists(),
        ])
        if has_academic_history:
            return fail(
                "Akademik yozuvlari mavjud foydalanuvchining rolini o‘zgartirib bo‘lmaydi. "
                "Yangi rol uchun alohida hisob yarating va eski hisobni faolsizlantiring.",
                400,
            )

    next_active = target.is_active
    if "is_active" in data:
        raw_active = data.get("is_active")
        if isinstance(raw_active, bool):
            next_active = raw_active
        else:
            normalized = str(raw_active).strip().lower()
            if normalized not in {"1", "0", "true", "false", "yes", "no", "on", "off"}:
                return fail("Hisob holati true yoki false bo‘lishi kerak.")
            next_active = normalized in {"1", "true", "yes", "on"}

    if target.pk == request.user.pk and (not next_active or next_role != User.Role.ADMIN):
        return fail("O‘z hisobingizni faolsizlantirish yoki administrator rolidan tushirish mumkin emas.", 400)

    removing_active_admin = (
        target.is_active and target.role == User.Role.ADMIN
        and (not next_active or next_role != User.Role.ADMIN)
    )
    if removing_active_admin and User.objects.filter(role=User.Role.ADMIN, is_active=True).count() <= 1:
        return fail("Tizimda kamida bitta faol administrator qolishi kerak.", 400)

    next_email = str(data.get("email", target.email)).strip().lower()
    if email_is_in_use(next_email, exclude_user_id=target.pk):
        return fail("Bu elektron pochta boshqa hisobga biriktirilgan.", errors={"email": "Email band."})
    target.first_name = str(data.get("first_name", target.first_name)).strip()[:150]
    target.last_name = str(data.get("last_name", target.last_name)).strip()[:150]
    target.email = next_email[:254]
    target.phone = str(data.get("phone", target.phone)).strip()[:25]
    target.role = next_role
    target.is_active = next_active
    try:
        target.full_clean(exclude=["password", "last_login", "groups", "user_permissions"])
        target.save()
    except ValidationError as exc:
        return fail("Foydalanuvchi ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Ma’lumotlarni saqlashda takroriy qiymat aniqlandi.")
    return ok(user_data(target) | {"is_active": target.is_active, "date_joined": target.date_joined.isoformat()})


@require_http_methods(["GET", "POST"])
@api_auth
def attendance(request):
    user = request.user
    if request.method == "GET":
        records = AttendanceRecord.objects.select_related(
            "student", "marked_by", "teaching_assignment__group",
            "teaching_assignment__subject", "teaching_assignment__teacher",
        )
        teachings_data = []
        if user.role == User.Role.STUDENT:
            records = records.filter(student=user)
        else:
            teachings = TeachingAssignment.objects.select_related(
                "group", "subject", "teacher"
            ).prefetch_related(
                Prefetch(
                    "group__memberships",
                    queryset=GroupMembership.objects.filter(student__is_active=True).select_related("student"),
                    to_attr="active_memberships",
                )
            )
            if user.role == User.Role.TEACHER:
                teachings = teachings.filter(teacher=user)
                records = records.filter(teaching_assignment__teacher=user)
            for teaching in teachings:
                students = [
                    student_summary_data(membership.student)
                    for membership in teaching.group.active_memberships
                ]
                teachings_data.append({"teaching": teaching_data(teaching), "students": students})

        date_filter = request.GET.get("date")
        if date_filter:
            parsed = parse_date(date_filter)
            if not parsed:
                return fail("Sana YYYY-MM-DD formatida bo‘lishi kerak.")
            records = records.filter(date=parsed)

        unread_count = UserNotification.objects.filter(recipient=user, read_at__isnull=True).count()
        pagination = None
        if user.role == User.Role.STUDENT:
            try:
                page_data = paginated_payload(request, records.order_by("-date", "-pk"), attendance_data)
            except ValueError as exc:
                return fail(str(exc))
            if page_data is not None:
                items = page_data["items"]
                pagination = page_data["pagination"]
            else:
                items = [attendance_data(item) for item in records.order_by("-date", "-pk")[:500]]
        else:
            # Teacher/admin views need the selected date's full roster history
            # to pre-populate attendance forms; keep the legacy bounded result.
            items = [attendance_data(item) for item in records.order_by("-date", "-pk")[:500]]
        payload = {
            "items": items,
            "teachings": teachings_data,
            "unread_count": unread_count,
        }
        if pagination is not None:
            payload["pagination"] = pagination
        return ok(payload)

    if user.role not in [User.Role.TEACHER, User.Role.ADMIN]:
        return fail("Davomatni faqat o‘qituvchi yoki administrator belgilashi mumkin.", 403)
    data = body_data(request)
    try:
        teaching = TeachingAssignment.objects.select_related("group", "subject", "teacher").get(
            pk=int(data.get("teaching_assignment"))
        )
    except (TeachingAssignment.DoesNotExist, TypeError, ValueError):
        return fail("Guruh va fan biriktiruvini tanlang.")
    if user.role == User.Role.TEACHER and teaching.teacher_id != user.id:
        return fail("Bu guruh uchun davomat belgilash huquqingiz yo‘q.", 403)

    attendance_date = parse_date(str(data.get("date", "")))
    if not attendance_date:
        return fail("Davomat sanasini YYYY-MM-DD formatida kiriting.")
    if attendance_date > timezone.localdate():
        return fail("Kelajak sanasi uchun davomat belgilab bo‘lmaydi.")

    rows = data.get("records")
    if not isinstance(rows, list) or not rows or len(rows) > 250:
        return fail("Davomat uchun 1–250 ta o‘quvchi yozuvi yuboring.")

    valid_statuses = {choice for choice, _label in AttendanceRecord.Status.choices}
    allowed_students = set(GroupMembership.objects.filter(
        group=teaching.group, student__is_active=True
    ).values_list("student_id", flat=True))
    seen_students = set()
    validated_rows = []
    for row in rows:
        if not isinstance(row, dict):
            return fail("Davomat yozuvi noto‘g‘ri formatda.")
        try:
            student_id = int(row.get("student_id"))
        except (TypeError, ValueError):
            return fail("O‘quvchi identifikatori noto‘g‘ri.")
        status = str(row.get("status", "")).upper()
        if student_id not in allowed_students or student_id in seen_students:
            return fail("O‘quvchi ushbu guruhga tegishli emas yoki takrorlangan.", 400)
        if status not in valid_statuses:
            return fail("Davomat holati noto‘g‘ri.")
        seen_students.add(student_id)
        validated_rows.append((student_id, status, str(row.get("note", "")).strip()[:250]))

    changed_absent = []
    with transaction.atomic():
        for student_id, status, note in validated_rows:
            record, created = AttendanceRecord.objects.get_or_create(
                teaching_assignment=teaching, student_id=student_id, date=attendance_date,
                defaults={"status": status, "note": note, "marked_by": user},
            )
            if not created:
                previous_status = record.status
                record.status = status
                record.note = note
                record.marked_by = user
                record.save(update_fields=["status", "note", "marked_by", "updated_at"])
                created = previous_status != status
            if status in [AttendanceRecord.Status.ABSENT, AttendanceRecord.Status.LATE] and created:
                changed_absent.append(record.student)

        create_notifications(
            changed_absent, actor=user, kind=UserNotification.Kind.ATTENDANCE,
            title="Davomat qayd etildi",
            body=f"{teaching.subject.name}, {attendance_date:%d.%m.%Y}: kelmagan yoki kechikkan deb belgilandingiz.",
            link="/attendance",
        )

    return ok({"saved": len(rows), "date": attendance_date.isoformat()})


@require_GET
@api_auth
def notifications(request):
    qs = UserNotification.objects.filter(recipient=request.user).select_related("actor").order_by("-created_at", "-pk")
    unread_count = qs.filter(read_at__isnull=True).count()
    try:
        page_data = paginated_payload(request, qs, notification_data)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok({"unread_count": unread_count, **page_data})
    return ok({"items": [notification_data(item) for item in qs[:100]], "unread_count": unread_count})


@require_POST
@api_auth
def notification_read(request, pk):
    item = UserNotification.objects.filter(pk=pk, recipient=request.user).first()
    if not item:
        return fail("Bildirishnoma topilmadi.", 404)
    if item.read_at is None:
        item.read_at = timezone.now()
        item.save(update_fields=["read_at"])
    return ok(notification_data(item))


@require_POST
@api_auth
def notifications_read_all(request):
    updated = UserNotification.objects.filter(
        recipient=request.user, read_at__isnull=True
    ).update(read_at=timezone.now())
    return ok({"updated": updated})


@require_GET
@api_auth
def report_export(request):
    kind = request.GET.get("kind", "grades").lower()
    if kind not in {"grades", "attendance", "users"}:
        return fail("Hisobot turi noto‘g‘ri.")
    if kind == "users" and request.user.role != User.Role.ADMIN:
        return fail("Foydalanuvchilar hisobotini faqat administrator yuklab olishi mumkin.", 403)
    if kind == "grades" and request.user.role not in [User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN]:
        return fail("Hisobotga ruxsat yo‘q.", 403)

    class Echo:
        def write(self, value):
            return value

    writer = csv.writer(Echo())

    def safe_row(values):
        # Prevent spreadsheet formula execution even when whitespace precedes
        # the formula marker (a common CSV-injection bypass).
        cleaned = []
        for value in values:
            if isinstance(value, str) and value.lstrip()[:1] in {"=", "+", "-", "@"}:
                value = "'" + value
            cleaned.append(value)
        return writer.writerow(cleaned)

    if kind == "grades":
        def rows():
            yield ["Topshiriq", "Fan", "Guruh", "O‘quvchi", "Holat", "Ball", "Maksimal ball", "Topshirilgan vaqt", "Baholangan vaqt", "Izoh"]
            qs = Submission.objects.select_related(
                "assignment__teaching_assignment__subject", "assignment__teaching_assignment__group",
                "assignment__teaching_assignment__teacher", "student",
            ).order_by("-submitted_at", "-pk")
            if request.user.role == User.Role.STUDENT:
                qs = qs.filter(student=request.user)
            elif request.user.role == User.Role.TEACHER:
                qs = qs.filter(assignment__teaching_assignment__teacher=request.user)
            for item in qs.iterator(chunk_size=500):
                yield [
                    item.assignment.title, item.assignment.teaching_assignment.subject.name,
                    item.assignment.teaching_assignment.group.name, item.student.display_name,
                    item.get_status_display(), item.score if item.score is not None else "",
                    item.assignment.max_score, timezone.localtime(item.submitted_at).strftime("%Y-%m-%d %H:%M"),
                    timezone.localtime(item.graded_at).strftime("%Y-%m-%d %H:%M") if item.graded_at else "",
                    item.feedback,
                ]

    elif kind == "attendance":
        def rows():
            yield ["Sana", "Fan", "Guruh", "O‘quvchi", "Holat", "Izoh", "Belgilagan"]
            qs = AttendanceRecord.objects.select_related(
                "student", "marked_by", "teaching_assignment__subject", "teaching_assignment__group",
                "teaching_assignment__teacher",
            ).order_by("-date", "-pk")
            if request.user.role == User.Role.STUDENT:
                qs = qs.filter(student=request.user)
            elif request.user.role == User.Role.TEACHER:
                qs = qs.filter(teaching_assignment__teacher=request.user)
            for item in qs.iterator(chunk_size=500):
                yield [
                    item.date.isoformat(), item.teaching_assignment.subject.name,
                    item.teaching_assignment.group.name, item.student.display_name,
                    item.get_status_display(), item.note, item.marked_by.display_name,
                ]
    else:
        def rows():
            yield ["ID", "Login", "Ism", "Familiya", "Email", "Telefon", "Rol", "Holat", "Ro‘yxatdan o‘tgan"]
            qs = User.objects.all().order_by("role", "last_name", "first_name", "pk")
            for item in qs.iterator(chunk_size=500):
                yield [
                    item.pk, item.username, item.first_name, item.last_name, item.email,
                    item.phone, item.get_role_display(), "Faol" if item.is_active else "Faol emas",
                    timezone.localtime(item.date_joined).strftime("%Y-%m-%d %H:%M"),
                ]

    def stream_rows():
        # Excel-compatible UTF-8 BOM for Uzbek characters.
        yield "\ufeff"
        for row in rows():
            yield safe_row(row)

    response = StreamingHttpResponse(stream_rows(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="edutrack-{kind}-{timezone.localdate().isoformat()}.csv"'
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["Pragma"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@require_GET
@api_roles(User.Role.ADMIN)
def admin_groups(request):
    groups = StudyGroup.objects.annotate(
        students_count=Count("memberships__student", filter=Q(memberships__student__is_active=True), distinct=True),
        teachers_count=Count("teaching_assignments__teacher", distinct=True),
    ).order_by("name", "pk")
    search = request.GET.get("q", "").strip()[:100]
    if search:
        groups = groups.filter(Q(name__icontains=search) | Q(code__icontains=search) | Q(description__icontains=search))
    active = request.GET.get("active", "").lower()
    if active in {"true", "1", "false", "0"}:
        groups = groups.filter(is_active=active in {"true", "1"})
    serialize = lambda item: {
        "id": item.id, "name": item.name, "code": item.code,
        "description": item.description, "is_active": item.is_active,
        "students_count": item.students_count,
        "teachers_count": item.teachers_count,
    }
    try:
        page_data = paginated_payload(request, groups, serialize)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok(page_data)
    return ok([serialize(item) for item in groups])


@require_http_methods(["PATCH", "PUT", "DELETE"])
@api_roles(User.Role.ADMIN)
def admin_group_detail(request, pk):
    try:
        item = StudyGroup.objects.get(pk=pk)
    except StudyGroup.DoesNotExist:
        return fail("Guruh topilmadi.", 404)
    # Group deletion is deliberately a soft archive: membership, attendance,
    # assignments and results must remain available for academic history.
    if request.method == "DELETE":
        item.is_active = False
        item.save(update_fields=["is_active"])
        return ok({"id": item.id, "is_active": False, "archived": True})
    data = body_data(request)
    allowed = {"name", "code", "description", "is_active"}
    if not data or set(data) - allowed:
        return fail("Guruh uchun faqat name, code, description va is_active maydonlarini yuboring.")
    if "name" in data:
        item.name = str(data["name"]).strip()
    if "code" in data:
        item.code = str(data["code"]).strip().upper()
    if "description" in data:
        item.description = str(data["description"]).strip()
    if "is_active" in data:
        value = data["is_active"]
        if isinstance(value, bool):
            item.is_active = value
        elif str(value).lower() in {"true", "1"}:
            item.is_active = True
        elif str(value).lower() in {"false", "0"}:
            item.is_active = False
        else:
            return fail("is_active qiymati true yoki false bo‘lishi kerak.")
    try:
        with transaction.atomic():
            item.full_clean()
            item.save()
    except ValidationError as exc:
        return fail("Guruh ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Bu guruh nomi yoki kodi band.", 409)
    return ok({"id": item.id, "name": item.name, "code": item.code, "description": item.description, "is_active": item.is_active})


@require_POST
@api_roles(User.Role.ADMIN)
def admin_create_group(request):
    data = body_data(request)
    name = str(data.get("name", "")).strip()
    code = str(data.get("code", "")).strip().upper()
    if not name or not code:
        return fail("Guruh nomi va kodi majburiy.")
    item = StudyGroup(name=name, code=code, description=str(data.get("description", "")).strip())
    try:
        with transaction.atomic():
            item.full_clean()
            item.save()
    except ValidationError as exc:
        return fail("Guruh ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Bu guruh nomi yoki kodi band.", 409)
    return ok({"id": item.id, "name": item.name, "code": item.code}, status=201)


@require_GET
@api_roles(User.Role.ADMIN)
def admin_subjects(request):
    subjects = Subject.objects.all().order_by("name", "pk")
    search = request.GET.get("q", "").strip()[:100]
    if search:
        subjects = subjects.filter(Q(name__icontains=search) | Q(code__icontains=search) | Q(description__icontains=search))
    serialize = lambda item: {
        "id": item.id, "name": item.name, "code": item.code,
        "description": item.description, "color": item.color,
    }
    try:
        page_data = paginated_payload(request, subjects, serialize)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok(page_data)
    return ok([serialize(item) for item in subjects])


@require_http_methods(["PATCH", "PUT", "DELETE"])
@api_roles(User.Role.ADMIN)
def admin_subject_detail(request, pk):
    try:
        item = Subject.objects.get(pk=pk)
    except Subject.DoesNotExist:
        return fail("Fan topilmadi.", 404)
    if request.method == "DELETE":
        if item.teaching_assignments.exists():
            return fail("Bu fan dars biriktiruvlarida ishlatilmoqda. Avval bog‘langan dars biriktiruvlarini xavfsiz arxivlang.", 409)
        try:
            item.delete()
        except ProtectedError:
            return fail("Bu fan akademik yozuvlar bilan bog‘langan va o‘chirib bo‘lmaydi.", 409)
        return ok({"id": pk, "deleted": True})
    data = body_data(request)
    allowed = {"name", "code", "description", "color"}
    if not data or set(data) - allowed:
        return fail("Fan uchun faqat name, code, description va color maydonlarini yuboring.")
    if "name" in data:
        item.name = str(data["name"]).strip()
    if "code" in data:
        item.code = str(data["code"]).strip().upper()
    if "description" in data:
        item.description = str(data["description"]).strip()
    if "color" in data:
        color = str(data["color"]).strip()
        if len(color) != 7 or not color.startswith("#") or any(ch not in "0123456789abcdefABCDEF" for ch in color[1:]):
            return fail("Fan rangi #RRGGBB formatida bo‘lishi kerak.")
        item.color = color
    try:
        with transaction.atomic():
            item.full_clean()
            item.save()
    except ValidationError as exc:
        return fail("Fan ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Bu fan nomi yoki kodi band.", 409)
    return ok({"id": item.id, "name": item.name, "code": item.code, "description": item.description, "color": item.color})


@require_POST
@api_roles(User.Role.ADMIN)
def admin_create_subject(request):
    data = body_data(request)
    name = str(data.get("name", "")).strip()
    code = str(data.get("code", "")).strip().upper()
    if not name or not code:
        return fail("Fan nomi va kodi majburiy.")
    color = str(data.get("color", "#2563eb")).strip()
    if len(color) != 7 or not color.startswith("#") or any(ch not in "0123456789abcdefABCDEF" for ch in color[1:]):
        return fail("Fan rangi #RRGGBB formatida bo‘lishi kerak.")
    item = Subject(name=name, code=code, description=str(data.get("description", "")).strip(), color=color)
    try:
        with transaction.atomic():
            item.full_clean()
            item.save()
    except ValidationError as exc:
        return fail("Fan ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Bu fan nomi yoki kodi band.", 409)
    return ok({"id": item.id, "name": item.name, "code": item.code}, status=201)


@require_GET
@api_roles(User.Role.ADMIN)
def admin_teachings(request):
    queryset = TeachingAssignment.objects.select_related("group", "subject", "teacher").order_by("group__name", "subject__name", "pk")
    search = request.GET.get("q", "").strip()[:100]
    if search:
        queryset = queryset.filter(
            Q(group__name__icontains=search) | Q(group__code__icontains=search)
            | Q(subject__name__icontains=search) | Q(subject__code__icontains=search)
            | Q(teacher__first_name__icontains=search) | Q(teacher__last_name__icontains=search)
            | Q(teacher__username__icontains=search)
        )
    try:
        page_data = paginated_payload(request, queryset, teaching_data)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok(page_data)
    return ok([teaching_data(item) for item in queryset])


@require_http_methods(["PATCH", "PUT", "DELETE"])
@api_roles(User.Role.ADMIN)
def admin_teaching_detail(request, pk):
    if request.method == "DELETE":
        try:
            with transaction.atomic():
                item = TeachingAssignment.objects.select_for_update().select_related("group", "subject", "teacher").get(pk=pk)
                has_history = (
                    item.assignments.exists() or item.materials.exists()
                    or item.attendance_records.exists() or item.schedule_entries.exists()
                )
                if has_history:
                    return fail("Bu dars biriktiruvida jadval, topshiriq, material yoki davomat tarixi mavjud. Akademik tarixni yo‘qotmaslik uchun o‘chirish bloklandi.", 409)
                item.delete()
        except TeachingAssignment.DoesNotExist:
            return fail("Dars biriktiruvi topilmadi.", 404)
        return ok({"id": pk, "deleted": True})
    data = body_data(request)
    if not data or set(data) - {"group", "subject", "teacher"}:
        return fail("Faqat group, subject va teacher identifikatorlarini yuboring.")
    try:
        with transaction.atomic():
            item = TeachingAssignment.objects.select_for_update().select_related("group", "subject", "teacher").get(pk=pk)
            if item.assignments.exists() or item.materials.exists() or item.attendance_records.exists() or item.schedule_entries.exists():
                return fail("Akademik tarix yoki jadval yozuvi mavjudligi sababli darsning guruh/fan/o‘qituvchi bog‘lanishini o‘zgartirib bo‘lmaydi.", 409)
            if "group" in data:
                item.group = StudyGroup.objects.get(pk=int(data["group"]))
            if "subject" in data:
                item.subject = Subject.objects.get(pk=int(data["subject"]))
            if "teacher" in data:
                item.teacher = User.objects.get(pk=int(data["teacher"]), role=User.Role.TEACHER)
            item.full_clean()
            item.save()
    except TeachingAssignment.DoesNotExist:
        return fail("Dars biriktiruvi topilmadi.", 404)
    except (StudyGroup.DoesNotExist, Subject.DoesNotExist, User.DoesNotExist, TypeError, ValueError):
        return fail("Guruh, fan yoki o‘qituvchini tekshiring.")
    except ValidationError as exc:
        return fail("Dars biriktiruvi ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Bu dars biriktiruvi allaqachon mavjud.", 409)
    return ok(teaching_data(item))


@require_POST
@api_roles(User.Role.ADMIN)
def admin_create_teaching(request):
    data = body_data(request)
    try:
        group = StudyGroup.objects.get(pk=int(data.get("group")))
        subject = Subject.objects.get(pk=int(data.get("subject")))
        teacher = User.objects.get(pk=int(data.get("teacher")), role=User.Role.TEACHER)
    except (StudyGroup.DoesNotExist, Subject.DoesNotExist, User.DoesNotExist, TypeError, ValueError):
        return fail("Guruh, fan yoki o‘qituvchini tekshiring.")
    try:
        with transaction.atomic():
            item = TeachingAssignment(group=group, subject=subject, teacher=teacher)
            item.full_clean()
            item.save()
    except ValidationError as exc:
        return fail("Dars biriktiruvi ma’lumotlarini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    except IntegrityError:
        return fail("Bu o‘qituvchi, guruh va fan biriktiruvi allaqachon mavjud.", 409)
    return ok(teaching_data(item), status=201)


@require_POST
@api_roles(User.Role.ADMIN)
def admin_add_student_to_group(request):
    data = body_data(request)
    try:
        group = StudyGroup.objects.get(pk=int(data.get("group")))
        student = User.objects.get(pk=int(data.get("student")), role=User.Role.STUDENT)
        _membership, created = GroupMembership.objects.get_or_create(group=group, student=student)
    except (StudyGroup.DoesNotExist, User.DoesNotExist, TypeError, ValueError):
        return fail("Guruh yoki o‘quvchi topilmadi.")
    return ok({"added": created, "already_member": not created}, status=201 if created else 200)


@require_http_methods(["DELETE"])
@api_roles(User.Role.ADMIN)
def admin_group_membership_detail(request, pk):
    try:
        membership = GroupMembership.objects.get(pk=pk)
    except GroupMembership.DoesNotExist:
        return fail("Guruh a’zoligi topilmadi.", 404)
    membership.delete()
    return ok({"id": pk, "removed": True, "history_preserved": True})


@require_GET
@api_roles(User.Role.ADMIN)
def admin_schedule(request):
    qs = ScheduleEntry.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher").order_by("weekday", "start_time", "pk")
    search = request.GET.get("q", "").strip()[:100]
    if search:
        qs = qs.filter(
            Q(room__icontains=search) | Q(teaching_assignment__group__name__icontains=search)
            | Q(teaching_assignment__subject__name__icontains=search)
            | Q(teaching_assignment__teacher__first_name__icontains=search)
            | Q(teaching_assignment__teacher__last_name__icontains=search)
        )
    weekday = request.GET.get("weekday", "").strip()
    if weekday:
        try:
            day_value = int(weekday)
        except ValueError:
            return fail("Hafta kuni 0–6 oralig‘ida bo‘lishi kerak.")
        if day_value < 0 or day_value > 6:
            return fail("Hafta kuni 0–6 oralig‘ida bo‘lishi kerak.")
        qs = qs.filter(weekday=day_value)
    try:
        page_data = paginated_payload(request, qs, schedule_data)
    except ValueError as exc:
        return fail(str(exc))
    if page_data is not None:
        return ok(page_data)
    return ok([schedule_data(item) for item in qs])


@require_http_methods(["PATCH", "PUT", "DELETE"])
@api_roles(User.Role.ADMIN)
def admin_schedule_detail(request, pk):
    try:
        item = ScheduleEntry.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher").get(pk=pk)
    except ScheduleEntry.DoesNotExist:
        return fail("Jadval yozuvi topilmadi.", 404)
    if request.method == "DELETE":
        item.delete()
        return ok({"id": pk, "deleted": True})
    data = body_data(request)
    allowed = {"teaching_assignment", "weekday", "start_time", "end_time", "room"}
    if not data or set(data) - allowed:
        return fail("Jadval uchun ruxsat etilgan maydonlarni yuboring.")
    try:
        if "teaching_assignment" in data:
            item.teaching_assignment = TeachingAssignment.objects.get(pk=int(data["teaching_assignment"]))
        if "weekday" in data:
            item.weekday = int(data["weekday"])
        if "start_time" in data:
            item.start_time = parse_time(str(data["start_time"]))
        if "end_time" in data:
            item.end_time = parse_time(str(data["end_time"]))
        if "room" in data:
            item.room = str(data["room"]).strip()
    except (TeachingAssignment.DoesNotExist, TypeError, ValueError):
        return fail("Dars biriktiruvini va vaqt ma’lumotlarini tekshiring.")
    if item.weekday < 0 or item.weekday > 6 or item.start_time is None or item.end_time is None:
        return fail("Hafta kuni va dars vaqtlarini to‘g‘ri kiriting.")
    try:
        item.full_clean()
        item.save()
    except ValidationError as exc:
        return fail("Jadval yozuvini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    return ok(schedule_data(item))


def schedule_data(item):
    return {
        "id": item.id, "weekday": item.weekday, "weekday_label": item.get_weekday_display(),
        "start_time": item.start_time.strftime("%H:%M"), "end_time": item.end_time.strftime("%H:%M"),
        "room": item.room, "teaching": teaching_data(item.teaching_assignment),
    }


@require_POST
@api_roles(User.Role.ADMIN)
def admin_create_schedule(request):
    data = body_data(request)
    try:
        teaching = TeachingAssignment.objects.select_related("group", "subject", "teacher").get(pk=int(data.get("teaching_assignment")))
        weekday = int(data.get("weekday"))
        start_time = parse_time(str(data.get("start_time", "")))
        end_time = parse_time(str(data.get("end_time", "")))
    except (TeachingAssignment.DoesNotExist, TypeError, ValueError):
        return fail("Dars biriktiruvini va hafta kunini tanlang.")
    if weekday < 0 or weekday > 6 or not start_time or not end_time:
        return fail("Hafta kuni va dars vaqtlarini to‘g‘ri kiriting.")
    item = ScheduleEntry(
        teaching_assignment=teaching, weekday=weekday, start_time=start_time,
        end_time=end_time, room=str(data.get("room", "")).strip(),
    )
    try:
        item.full_clean()
        item.save()
    except ValidationError as exc:
        return fail("Dars jadvalini tekshiring.", errors=exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages})
    return ok(schedule_data(item), status=201)



@require_http_methods(["GET", "PATCH"])
@api_auth
def profile(request):
    """Read or update the signed-in user's own profile."""
    if request.method == "GET":
        return ok(user_data(request.user))

    data = body_data(request)
    allowed = {"first_name", "last_name", "email", "phone"}
    if not any(key in data for key in allowed):
        return fail("O'zgartirish uchun kamida bitta maydon yuboring.")

    user = request.user
    user.first_name = str(data.get("first_name", user.first_name)).strip()[:150]
    user.last_name = str(data.get("last_name", user.last_name)).strip()[:150]
    user.email = str(data.get("email", user.email)).strip().lower()[:254]
    user.phone = str(data.get("phone", user.phone)).strip()[:25]

    if user.email and User.objects.filter(email__iexact=user.email).exclude(pk=user.pk).exists():
        return fail("Bu elektron pochta boshqa hisobga biriktirilgan.", errors={"email": "Email band."})
    try:
        user.full_clean(exclude=["password", "last_login", "groups", "user_permissions"])
        user.save(update_fields=["first_name", "last_name", "email", "phone", "is_staff"])
    except ValidationError as exc:
        detail = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
        return fail("Profil ma'lumotlarini tekshiring.", errors=detail)
    except IntegrityError:
        return fail("Bu elektron pochta boshqa hisobga biriktirilgan.", errors={"email": "Email band."})
    return ok(user_data(user))


@require_POST
@api_auth
def profile_change_password(request):
    data = body_data(request)
    current_password = str(data.get("current_password", ""))
    new_password = str(data.get("new_password", ""))
    confirm = str(data.get("password_confirm", ""))
    if not current_password or not new_password or not confirm:
        return fail("Barcha parol maydonlarini to'ldiring.")
    if len(current_password) > 256 or len(new_password) > 256 or len(confirm) > 256:
        return fail("Parol 256 belgidan oshmasligi kerak.")
    if not request.user.check_password(current_password):
        return fail("Joriy parol noto'g'ri.", errors={"current_password": "Joriy parol noto'g'ri."})
    if new_password != confirm:
        return fail("Yangi parollar mos emas.", errors={"password_confirm": "Parollar mos emas."})
    try:
        validate_password(new_password, request.user)
    except ValidationError as exc:
        return fail("Yangi parol xavfsizlik talablariga mos emas.", errors={"new_password": list(exc.messages)})
    request.user.set_password(new_password)
    request.user.save(update_fields=["password"])
    update_session_auth_hash(request, request.user)
    return ok({"password_changed": True})


@require_POST
@ensure_csrf_cookie
def password_reset_request(request):
    """Send a time-limited reset link without revealing whether an email exists."""
    data = body_data(request)
    email_address = str(data.get("email", "")).strip().lower()
    if not email_address:
        return fail("Elektron pochta manzilini kiriting.")
    if len(email_address) > 254:
        return fail("Elektron pochta manzili juda uzun.")

    rate_keys = _auth_rate_limit_keys(request, "password-reset", email_address)
    if _auth_rate_limit_response(rate_keys):
        # Keep exactly the same public response to avoid account enumeration.
        return ok({"message": "Agar ushbu manzil faol EduTrack hisobiga biriktirilgan bo'lsa, tiklash havolasi yuborildi."})
    _record_auth_failures(
        rate_keys, ip_limit=RESET_IP_LIMIT, identity_limit=RESET_IDENTITY_LIMIT,
        window=RESET_WINDOW, block=RESET_BLOCK,
    )

    user = User.objects.filter(email__iexact=email_address, is_active=True).exclude(email="").first()
    if user:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        base_url = settings.FRONTEND_BASE_URL.rstrip("/")
        reset_url = f"{base_url}/#/reset-password/{uid}/{token}"
        body = (
            f"Assalomu alaykum, {user.display_name}.\n\n"
            "EduTrack hisobingiz parolini yangilash uchun quyidagi havolani oching:\n"
            f"{reset_url}\n\n"
            "Havola bir soat davomida amal qiladi. Agar bu so'rovni siz yubormagan bo'lsangiz, xabarni e'tiborsiz qoldiring."
        )
        try:
            send_mail(
                subject="EduTrack — parolni tiklash",
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:
            # Keep the public response identical for existing and unknown addresses.
            # Mail delivery failures are logged for the operator, not exposed to clients.
            logger.exception("EduTrack password reset email could not be sent")

    return ok({"message": "Agar ushbu manzil faol EduTrack hisobiga biriktirilgan bo'lsa, tiklash havolasi yuborildi."})


@require_POST
def password_reset_confirm(request):
    data = body_data(request)
    uidb64 = str(data.get("uid", ""))
    token = str(data.get("token", ""))
    new_password = str(data.get("new_password", ""))
    confirm = str(data.get("password_confirm", ""))
    if not all([uidb64, token, new_password, confirm]):
        return fail("Tiklash havolasi va barcha parol maydonlari talab qilinadi.")
    if len(uidb64) > 128 or len(token) > 256 or len(new_password) > 256 or len(confirm) > 256:
        return fail("Tiklash ma’lumotlari ruxsat etilgan uzunlikdan oshdi.")
    if new_password != confirm:
        return fail("Yangi parollar mos emas.", errors={"password_confirm": "Parollar mos emas."})
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=user_id, is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return fail("Tiklash havolasi yaroqsiz yoki muddati tugagan.", 400)
    if not default_token_generator.check_token(user, token):
        return fail("Tiklash havolasi yaroqsiz yoki muddati tugagan.", 400)
    try:
        validate_password(new_password, user)
    except ValidationError as exc:
        return fail("Yangi parol xavfsizlik talablariga mos emas.", errors={"new_password": list(exc.messages)})
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return ok({"password_reset": True})


def _month_shift(year, month, offset):
    index = year * 12 + month - 1 + offset
    return index // 12, index % 12 + 1


@require_GET
@api_roles(User.Role.ADMIN)
def admin_analytics(request):
    """Aggregated indicators for the administrator's analytics dashboard."""
    today = timezone.localdate()
    month_labels = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"]
    month_windows = []
    for offset in range(-5, 1):
        year, month = _month_shift(today.year, today.month, offset)
        start = date(year, month, 1)
        next_year, next_month = _month_shift(year, month, 1)
        end = date(next_year, next_month, 1)
        month_windows.append({
            "label": month_labels[month - 1],
            "month": f"{year}-{month:02d}",
            "attendance": 0,
            "graded_submissions": 0,
            "new_users": 0,
        })

    window_start = date.fromisoformat(month_windows[0]["month"] + "-01")
    next_year, next_month = _month_shift(today.year, today.month, 1)
    window_end = date(next_year, next_month, 1)
    start_datetime = timezone.make_aware(
        datetime.combine(window_start, time.min), timezone.get_current_timezone()
    )
    end_datetime = timezone.make_aware(
        datetime.combine(window_end, time.min), timezone.get_current_timezone()
    )

    attendance_counts = {
        row["month"].strftime("%Y-%m"): row["total"]
        for row in AttendanceRecord.objects.filter(
            date__gte=window_start, date__lt=window_end,
        ).annotate(month=TruncMonth("date")).values("month").annotate(total=Count("pk"))
    }
    graded_counts = {
        row["month"].strftime("%Y-%m"): row["total"]
        for row in Submission.objects.filter(
            status=Submission.Status.GRADED,
            submitted_at__gte=start_datetime,
            submitted_at__lt=end_datetime,
        ).annotate(month=TruncMonth("submitted_at")).values("month").annotate(total=Count("pk"))
    }
    user_counts = {
        row["month"].strftime("%Y-%m"): row["total"]
        for row in User.objects.filter(
            date_joined__gte=start_datetime,
            date_joined__lt=end_datetime,
        ).annotate(month=TruncMonth("date_joined")).values("month").annotate(total=Count("pk"))
    }
    for month in month_windows:
        month_key = month["month"]
        month["attendance"] = attendance_counts.get(month_key, 0)
        month["graded_submissions"] = graded_counts.get(month_key, 0)
        month["new_users"] = user_counts.get(month_key, 0)

    attendance_rows = AttendanceRecord.objects.values("status").annotate(total=Count("id"))
    attendance_breakdown = {status: 0 for status, _label in AttendanceRecord.Status.choices}
    for row in attendance_rows:
        attendance_breakdown[row["status"]] = row["total"]

    percentage = ExpressionWrapper(
        Cast(F("score"), FloatField()) * Value(100.0)
        / Cast(F("assignment__max_score"), FloatField()),
        output_field=FloatField(),
    )
    grade_stats = Submission.objects.filter(
        status=Submission.Status.GRADED,
        score__isnull=False,
        assignment__max_score__gt=0,
    ).annotate(score_percentage=percentage).aggregate(
        average=Avg("score_percentage"),
        bucket_0_49=Count("pk", filter=Q(score_percentage__gte=0, score_percentage__lt=50)),
        bucket_50_69=Count("pk", filter=Q(score_percentage__gte=50, score_percentage__lt=70)),
        bucket_70_84=Count("pk", filter=Q(score_percentage__gte=70, score_percentage__lt=85)),
        bucket_85_100=Count("pk", filter=Q(score_percentage__gte=85, score_percentage__lte=100)),
    )
    grade_buckets = [
        {"label": "0-49%", "total": grade_stats["bucket_0_49"]},
        {"label": "50-69%", "total": grade_stats["bucket_50_69"]},
        {"label": "70-84%", "total": grade_stats["bucket_70_84"]},
        {"label": "85-100%", "total": grade_stats["bucket_85_100"]},
    ]

    group_rows = StudyGroup.objects.annotate(
        student_total=Count("memberships", distinct=True),
    ).order_by("-student_total", "name")[:6]
    role_counts = {
        role: User.objects.filter(role=role, is_active=True).count()
        for role, _label in User.Role.choices
    }

    return ok({
        "totals": {
            "students": role_counts[User.Role.STUDENT],
            "teachers": role_counts[User.Role.TEACHER],
            "admins": role_counts[User.Role.ADMIN],
            "active_users": User.objects.filter(is_active=True).count(),
            "inactive_users": User.objects.filter(is_active=False).count(),
            "groups": StudyGroup.objects.count(),
            "subjects": Subject.objects.count(),
            "assignments": Assignment.objects.count(),
            "attendance_records": AttendanceRecord.objects.count(),
            "graded_submissions": Submission.objects.filter(status=Submission.Status.GRADED).count(),
        },
        "monthly": month_windows,
        "attendance_breakdown": attendance_breakdown,
        "grade_distribution": grade_buckets,
        "average_grade_percent": round(grade_stats["average"], 1) if grade_stats["average"] is not None else None,
        "top_groups": [{"name": item.name, "students": item.student_total} for item in group_rows],
    })


def _pdf_safe(value):
    text = str(value if value is not None else "—")
    replacements = {
        "‘": "'", "’": "'", "ʻ": "'", "ʼ": "'", "“": '"', "”": '"',
        "–": "-", "—": "-", "…": "...", "№": "No.",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return html.escape(text)


def _pdf_styles():
    styles = getSampleStyleSheet()
    font_regular = "Helvetica"
    font_bold = "Helvetica-Bold"
    reportlab_fonts = Path(reportlab.__file__).resolve().parent / "fonts"
    font_candidates = [
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"), Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf")),
        (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arial.ttf", Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "arialbd.ttf"),
        # ReportLab ships Vera fonts, giving the PDF exporter a portable
        # Unicode-capable fallback on minimal Docker/Linux installations.
        (reportlab_fonts / "Vera.ttf", reportlab_fonts / "VeraBd.ttf"),
    ]
    for candidate, bold_candidate in font_candidates:
        if candidate.exists():
            try:
                pdfmetrics.registerFont(TTFont("EduTrackSans", str(candidate)))
                font_regular = "EduTrackSans"
                if bold_candidate.exists():
                    pdfmetrics.registerFont(TTFont("EduTrackSansBold", str(bold_candidate)))
                    font_bold = "EduTrackSansBold"
                else:
                    font_bold = font_regular
                break
            except Exception:
                logger.warning("Unable to register PDF font %s", candidate, exc_info=True)
    styles.add(ParagraphStyle(
        name="EduTitle", parent=styles["Title"], fontName=font_bold,
        fontSize=18, leading=22, textColor=colors.HexColor("#172554"),
        alignment=TA_LEFT, spaceAfter=5 * mm,
    ))
    styles.add(ParagraphStyle(
        name="EduBody", parent=styles["BodyText"], fontName=font_regular,
        fontSize=8, leading=11, textColor=colors.HexColor("#334155"),
    ))
    styles.add(ParagraphStyle(
        name="EduSmall", parent=styles["BodyText"], fontName=font_regular,
        fontSize=7, leading=9, textColor=colors.HexColor("#64748b"),
    ))
    styles.add(ParagraphStyle(
        name="EduHeader", parent=styles["BodyText"], fontName=font_bold,
        fontSize=8, leading=10, textColor=colors.white,
    ))
    return styles, font_regular, font_bold


def _pdf_table(rows, styles, widths=None):
    prepared = []
    for row_index, row in enumerate(rows):
        style = styles["EduHeader"] if row_index == 0 else styles["EduBody"]
        prepared.append([Paragraph(_pdf_safe(cell), style) for cell in row])
    table = Table(prepared, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dbe3ef")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    return table


def _pdf_footer(canvas, document):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(18 * mm, 12 * mm, "EduTrack | Ta'lim boshqaruv platformasi")
    canvas.drawRightString(192 * mm, 12 * mm, f"Sahifa {document.page}")
    canvas.restoreState()


@require_GET
@api_auth
def report_pdf(request):
    kind = str(request.GET.get("kind", "attendance")).lower()
    if kind not in {"overview", "attendance", "grades"}:
        return fail("PDF hisobot turi noto'g'ri.")
    user = request.user
    if kind == "overview" and user.role != User.Role.ADMIN:
        return fail("Umumiy statistik hisobot faqat administrator uchun.", 403)

    styles, _font_regular, _font_bold = _pdf_styles()
    story = [Paragraph("EduTrack", styles["EduTitle"])]
    generated = timezone.localtime().strftime("%d.%m.%Y %H:%M")
    titles = {"overview": "Umumiy statistik hisobot", "attendance": "Davomat hisoboti", "grades": "Baholar hisoboti"}
    story.append(Paragraph(_pdf_safe(titles[kind]), styles["EduBody"]))
    story.append(Paragraph(f"Tayyorlandi: {_pdf_safe(generated)} | Foydalanuvchi: {_pdf_safe(user.display_name)}", styles["EduSmall"]))
    story.append(Spacer(1, 6 * mm))

    if kind == "overview":
        role_stats = [
            ["Ko'rsatkich", "Qiymat"],
            ["Faol o'quvchilar", User.objects.filter(role=User.Role.STUDENT, is_active=True).count()],
            ["Faol o'qituvchilar", User.objects.filter(role=User.Role.TEACHER, is_active=True).count()],
            ["Faol administratorlar", User.objects.filter(role=User.Role.ADMIN, is_active=True).count()],
            ["Guruhlar", StudyGroup.objects.count()],
            ["Fanlar", Subject.objects.count()],
            ["Topshiriqlar", Assignment.objects.count()],
            ["Davomat qaydlari", AttendanceRecord.objects.count()],
            ["Baholangan ishlar", Submission.objects.filter(status=Submission.Status.GRADED).count()],
        ]
        story.append(_pdf_table(role_stats, styles, widths=[115 * mm, 45 * mm]))
    elif kind == "attendance":
        qs = AttendanceRecord.objects.select_related(
            "student", "teaching_assignment__subject", "teaching_assignment__group",
        )
        if user.role == User.Role.STUDENT:
            qs = qs.filter(student=user)
        elif user.role == User.Role.TEACHER:
            qs = qs.filter(teaching_assignment__teacher=user)
        rows = [["Sana", "O'quvchi", "Fan", "Guruh", "Holat", "Izoh"]]
        for item in qs[:3000]:
            rows.append([
                item.date.isoformat(), item.student.display_name,
                item.teaching_assignment.subject.name, item.teaching_assignment.group.name,
                item.get_status_display(), item.note or "-",
            ])
        story.append(_pdf_table(rows, styles, widths=[24 * mm, 39 * mm, 34 * mm, 29 * mm, 24 * mm, 40 * mm]))
        if qs.count() > 3000:
            story.append(Spacer(1, 3 * mm))
            story.append(Paragraph("Hisobot 3000 ta eng yangi qayd bilan cheklangan.", styles["EduSmall"]))
    else:
        qs = Submission.objects.select_related(
            "assignment__teaching_assignment__subject", "assignment__teaching_assignment__group", "student",
        ).filter(status=Submission.Status.GRADED)
        if user.role == User.Role.STUDENT:
            qs = qs.filter(student=user)
        elif user.role == User.Role.TEACHER:
            qs = qs.filter(assignment__teaching_assignment__teacher=user)
        rows = [["Topshiriq", "O'quvchi", "Fan", "Guruh", "Ball", "Foiz"]]
        for item in qs[:3000]:
            percent = item.percentage
            rows.append([
                item.assignment.title, item.student.display_name,
                item.assignment.teaching_assignment.subject.name,
                item.assignment.teaching_assignment.group.name,
                f"{item.score}/{item.assignment.max_score}",
                f"{percent:.1f}%" if percent is not None else "-",
            ])
        story.append(_pdf_table(rows, styles, widths=[43 * mm, 36 * mm, 30 * mm, 27 * mm, 22 * mm, 22 * mm]))
        if qs.count() > 3000:
            story.append(Spacer(1, 3 * mm))
            story.append(Paragraph("Hisobot 3000 ta eng yangi qayd bilan cheklangan.", styles["EduSmall"]))

    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=landscape(A4) if kind != "overview" else A4,
        rightMargin=16 * mm, leftMargin=16 * mm, topMargin=16 * mm, bottomMargin=20 * mm,
        title=f"EduTrack - {titles[kind]}", author="EduTrack",
    )
    doc.build(story, onFirstPage=_pdf_footer, onLaterPages=_pdf_footer)
    response = HttpResponse(output.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="edutrack-{kind}-{timezone.localdate().isoformat()}.pdf"'
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["X-Content-Type-Options"] = "nosniff"
    return response

def frontend_app(request):
    """Serve the compiled React SPA when available; keep the legacy landing page as fallback."""
    index_file = settings.BASE_DIR / "static" / "react-build" / "index.html"
    if index_file.exists():
        return HttpResponse(index_file.read_text(encoding="utf-8"), content_type="text/html; charset=utf-8")
    return render(request, "home.html")
