from django.contrib.auth.decorators import login_required
from django.db.models import Avg
from django.shortcuts import render
from django.utils import timezone
from accounts.models import User
from academics.models import Announcement, GroupMembership, ScheduleEntry, StudyGroup, Subject, TeachingAssignment
from assignments.models import Assignment, Submission

@login_required
def index(request):
    user = request.user
    if user.role == User.Role.ADMIN:
        context = {
            "students_count": User.objects.filter(role=User.Role.STUDENT, is_active=True).count(),
            "teachers_count": User.objects.filter(role=User.Role.TEACHER, is_active=True).count(),
            "groups_count": StudyGroup.objects.count(),
            "subjects_count": Subject.objects.count(),
            "assignments_count": Assignment.objects.count(),
            "submissions_count": Submission.objects.count(),
        }
        return render(request, "dashboard/admin.html", context)

    if user.role == User.Role.TEACHER:
        teaching = TeachingAssignment.objects.filter(teacher=user)
        assignments = Assignment.objects.filter(teaching_assignment__teacher=user)
        context = {
            "classes_count": teaching.values("group_id").distinct().count(),
            "subjects_count": teaching.values("subject_id").distinct().count(),
            "students_count": GroupMembership.objects.filter(group_id__in=teaching.values("group_id")).values("student_id").distinct().count(),
            "assignments_count": assignments.count(),
            "pending_count": Submission.objects.filter(assignment__in=assignments, status=Submission.Status.SUBMITTED).count(),
            "recent_assignments": assignments.select_related("teaching_assignment__group", "teaching_assignment__subject").order_by("-created_at")[:5],
        }
        return render(request, "dashboard/teacher.html", context)

    memberships = GroupMembership.objects.filter(student=user)
    group_ids = memberships.values_list("group_id", flat=True)
    assignments = Assignment.objects.filter(teaching_assignment__group_id__in=group_ids, is_published=True)
    submissions = Submission.objects.filter(student=user)
    graded = submissions.filter(status=Submission.Status.GRADED)
    upcoming = assignments.filter(due_at__gte=timezone.now()).order_by("due_at")[:5]
    recent_grades = graded.select_related("assignment", "assignment__teaching_assignment__subject").order_by("-graded_at")[:5]
    avg_score = graded.aggregate(value=Avg("score"))["value"]
    context = {
        "courses_count": TeachingAssignment.objects.filter(group_id__in=group_ids).values("subject_id").distinct().count(),
        "pending_count": assignments.exclude(submissions__student=user).count() + submissions.filter(status=Submission.Status.SUBMITTED).count(),
        "graded_count": graded.count(),
        "average_score": round(float(avg_score), 1) if avg_score is not None else None,
        "upcoming": upcoming,
        "recent_grades": recent_grades,
        "announcements": Announcement.objects.filter(group__in=group_ids) | Announcement.objects.filter(group__isnull=True),
        "schedule_today": ScheduleEntry.objects.filter(teaching_assignment__group_id__in=group_ids, weekday=timezone.localtime().weekday()).select_related("teaching_assignment__subject", "teaching_assignment__teacher").order_by("start_time")[:4],
    }
    return render(request, "dashboard/student.html", context)
