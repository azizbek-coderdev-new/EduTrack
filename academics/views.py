from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from accounts.decorators import role_required
from accounts.models import User
from config.private_files import private_download
from .forms import AnnouncementForm, MaterialForm
from .models import Announcement, GroupMembership, Material, ScheduleEntry, StudyGroup, TeachingAssignment

@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def courses_view(request):
    if request.user.role == User.Role.STUDENT:
        group_ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
        courses = TeachingAssignment.objects.filter(group_id__in=group_ids).select_related("group", "subject", "teacher").distinct()
    elif request.user.role == User.Role.TEACHER:
        courses = TeachingAssignment.objects.filter(teacher=request.user).select_related("group", "subject", "teacher")
    else:
        courses = TeachingAssignment.objects.select_related("group", "subject", "teacher")
    return render(request, "academics/courses.html", {"courses": courses})

@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def schedule_view(request):
    entries = ScheduleEntry.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "teaching_assignment__teacher")
    if request.user.role == User.Role.STUDENT:
        ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
        entries = entries.filter(teaching_assignment__group_id__in=ids)
    elif request.user.role == User.Role.TEACHER:
        entries = entries.filter(teaching_assignment__teacher=request.user)
    return render(request, "academics/schedule.html", {"entries": entries})

@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def materials_view(request):
    materials = Material.objects.select_related("teaching_assignment__group", "teaching_assignment__subject", "uploaded_by")
    if request.user.role == User.Role.STUDENT:
        group_ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
        materials = materials.filter(teaching_assignment__group_id__in=group_ids)
    elif request.user.role == User.Role.TEACHER:
        materials = materials.filter(teaching_assignment__teacher=request.user)
    return render(request, "academics/materials.html", {"materials": materials})


@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def material_download_view(request, pk):
    material = get_object_or_404(
        Material.objects.select_related("teaching_assignment__group", "teaching_assignment__teacher"),
        pk=pk,
    )
    teaching = material.teaching_assignment
    allowed = request.user.role == User.Role.ADMIN
    if request.user.role == User.Role.TEACHER:
        allowed = teaching.teacher_id == request.user.id
    elif request.user.role == User.Role.STUDENT:
        allowed = GroupMembership.objects.filter(
            student=request.user, group_id=teaching.group_id
        ).exists()
    if not allowed:
        raise Http404("Material topilmadi.")
    return private_download(material.file, scan_status=material.scan_status)

@role_required(User.Role.TEACHER, User.Role.ADMIN)
def material_create_view(request):
    form = MaterialForm(request.POST or None, request.FILES or None)
    if request.user.role == User.Role.TEACHER:
        form.fields["teaching_assignment"].queryset = TeachingAssignment.objects.filter(teacher=request.user)
    if request.method == "POST" and form.is_valid():
        material = form.save(commit=False)
        material.uploaded_by = request.user
        material.save()
        messages.success(request, "O‘quv materiali muvaffaqiyatli yuklandi.")
        return redirect("academics:materials")
    return render(request, "academics/material_form.html", {"form": form})

@role_required(User.Role.STUDENT, User.Role.TEACHER, User.Role.ADMIN)
def announcements_view(request):
    announcements = Announcement.objects.select_related("author", "group")
    if request.user.role == User.Role.STUDENT:
        group_ids = GroupMembership.objects.filter(student=request.user).values_list("group_id", flat=True)
        announcements = announcements.filter(group__isnull=True) | announcements.filter(group_id__in=group_ids)
    elif request.user.role == User.Role.TEACHER:
        group_ids = TeachingAssignment.objects.filter(teacher=request.user).values_list("group_id", flat=True)
        announcements = announcements.filter(group__isnull=True) | announcements.filter(group_id__in=group_ids)
    return render(request, "academics/announcements.html", {"announcements": announcements.distinct()})

@role_required(User.Role.TEACHER, User.Role.ADMIN)
def announcement_create_view(request):
    form = AnnouncementForm(request.POST or None)
    if request.user.role == User.Role.TEACHER:
        form.fields["group"].queryset = StudyGroup.objects.filter(teaching_assignments__teacher=request.user).distinct()
        form.fields["group"].required = True
    if request.method == "POST" and form.is_valid():
        announcement = form.save(commit=False)
        if request.user.role == User.Role.TEACHER and not TeachingAssignment.objects.filter(teacher=request.user, group=announcement.group).exists():
            messages.error(request, "Bu guruhga e'lon joylash huquqingiz yo‘q.")
            return redirect("academics:announcements")
        announcement.author = request.user
        announcement.save()
        messages.success(request, "E'lon joylandi.")
        return redirect("academics:announcements")
    return render(request, "academics/announcement_form.html", {"form": form})
