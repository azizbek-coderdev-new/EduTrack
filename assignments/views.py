from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.db.models import Avg
from accounts.decorators import role_required
from accounts.models import User
from academics.models import GroupMembership, TeachingAssignment
from config.private_files import private_download
from .forms import AssignmentForm, GradeForm, SubmissionForm
from .models import Assignment, Submission

@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def assignment_list_view(request):
    assignments = Assignment.objects.filter(is_published=True).select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher")
    if request.user.role == User.Role.STUDENT:
        group_ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
        assignments = assignments.filter(teaching_assignment__group_id__in=group_ids)
        submissions = Submission.objects.filter(student=request.user, assignment__in=assignments)
        by_assignment = {item.assignment_id: item for item in submissions}
        for assignment in assignments:
            assignment.student_submission = by_assignment.get(assignment.id)
    elif request.user.role == User.Role.TEACHER:
        assignments = assignments.filter(teaching_assignment__teacher=request.user)
    return render(request, "assignments/list.html", {"assignments": assignments})

@role_required(User.Role.TEACHER, User.Role.ADMIN)
def assignment_create_view(request):
    form = AssignmentForm(request.POST or None, request.FILES or None)
    if request.user.role == User.Role.TEACHER:
        form.fields["teaching_assignment"].queryset = TeachingAssignment.objects.filter(teacher=request.user).select_related("group", "subject")
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        if request.user.role == User.Role.TEACHER and item.teaching_assignment.teacher_id != request.user.id:
            messages.error(request, "Bu guruhga topshiriq yaratish huquqingiz yo‘q.")
            return redirect("assignments:list")
        item.created_by = request.user
        item.save()
        messages.success(request, "Topshiriq muvaffaqiyatli yaratildi.")
        return redirect("assignments:list")
    return render(request, "assignments/form.html", {"form": form, "page_title": "Yangi topshiriq"})

@role_required(User.Role.STUDENT)
def assignment_detail_view(request, pk):
    assignment = get_object_or_404(Assignment.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher"), pk=pk, is_published=True)
    is_member = GroupMembership.objects.filter(student=request.user, group=assignment.teaching_assignment.group).exists()
    if not is_member:
        messages.error(request, "Bu topshiriq sizning guruhingizga tegishli emas.")
        return redirect("assignments:list")
    submission = Submission.objects.filter(assignment=assignment, student=request.user).first()
    form = SubmissionForm(request.POST or None, request.FILES or None, instance=submission)
    is_closed = timezone.now() > assignment.due_at
    if request.method == "POST":
        if is_closed:
            messages.error(request, "Topshirish muddati tugagan.")
        elif submission and submission.status == Submission.Status.GRADED:
            messages.error(request, "Baholangan ishni qayta yuborib bo‘lmaydi.")
        elif form.is_valid():
            item = form.save(commit=False)
            item.assignment = assignment
            item.student = request.user
            item.status = Submission.Status.SUBMITTED
            item.score = None
            item.feedback = ""
            item.graded_by = None
            item.graded_at = None
            item.save()
            messages.success(request, "Javobingiz muvaffaqiyatli yuborildi.")
            return redirect("assignments:detail", pk=pk)
    return render(request, "assignments/detail.html", {"assignment": assignment, "submission": submission, "form": form, "is_closed": is_closed})


@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def assignment_attachment_view(request, pk):
    assignment = get_object_or_404(
        Assignment.objects.select_related("teaching_assignment__group", "teaching_assignment__teacher"),
        pk=pk,
    )
    teaching = assignment.teaching_assignment
    allowed = request.user.role == User.Role.ADMIN
    if request.user.role == User.Role.TEACHER:
        allowed = teaching.teacher_id == request.user.id
    elif request.user.role == User.Role.STUDENT:
        allowed = assignment.is_published and GroupMembership.objects.filter(
            student=request.user, group_id=teaching.group_id
        ).exists()
    if not allowed:
        raise Http404("Topshiriq fayli topilmadi.")
    return private_download(assignment.attachment, scan_status=assignment.scan_status)


@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def submission_attachment_view(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related("student", "assignment__teaching_assignment__teacher"),
        pk=pk,
    )
    teaching = submission.assignment.teaching_assignment
    allowed = request.user.role == User.Role.ADMIN
    if request.user.role == User.Role.TEACHER:
        allowed = teaching.teacher_id == request.user.id
    elif request.user.role == User.Role.STUDENT:
        allowed = submission.student_id == request.user.id
    if not allowed:
        raise Http404("Yuborilgan fayl topilmadi.")
    return private_download(submission.attachment, scan_status=submission.scan_status)

@role_required(User.Role.TEACHER, User.Role.ADMIN)
def teacher_submissions_view(request):
    submissions = Submission.objects.select_related("student", "assignment", "assignment__teaching_assignment__group", "assignment__teaching_assignment__subject")
    if request.user.role == User.Role.TEACHER:
        submissions = submissions.filter(assignment__teaching_assignment__teacher=request.user)
    status = request.GET.get("status", "")
    if status in [Submission.Status.SUBMITTED, Submission.Status.GRADED]:
        submissions = submissions.filter(status=status)
    return render(request, "teacher/submissions.html", {"submissions": submissions, "selected_status": status})

@role_required(User.Role.TEACHER, User.Role.ADMIN)
def grade_submission_view(request, pk):
    submission = get_object_or_404(Submission.objects.select_related("assignment__teaching_assignment"), pk=pk)
    if request.user.role == User.Role.TEACHER and submission.assignment.teaching_assignment.teacher_id != request.user.id:
        messages.error(request, "Bu ishni baholash huquqingiz yo‘q.")
        return redirect("assignments:submissions")
    form = GradeForm(request.POST or None, instance=submission, max_score=submission.assignment.max_score)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.status = Submission.Status.GRADED
        item.graded_by = request.user
        item.graded_at = timezone.now()
        item.save()
        messages.success(request, "Ish baholandi.")
        return redirect("assignments:submissions")
    return render(request, "teacher/grade.html", {"form": form, "submission": submission})

@role_required(User.Role.STUDENT)
def grades_view(request):
    submissions = Submission.objects.filter(student=request.user, status=Submission.Status.GRADED).select_related(
        "assignment", "assignment__teaching_assignment__subject", "assignment__teaching_assignment__group", "graded_by"
    ).order_by("-graded_at")
    average = submissions.aggregate(value=Avg("score"))["value"]
    return render(request, "assignments/grades.html", {
        "submissions": submissions,
        "average_score": round(float(average), 1) if average is not None else None,
    })
