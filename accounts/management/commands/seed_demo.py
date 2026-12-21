from datetime import timedelta, time
from decimal import Decimal
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from accounts.models import User
from academics.models import Announcement, GroupMembership, ScheduleEntry, StudyGroup, Subject, TeachingAssignment
from assignments.models import Assignment, Submission

class Command(BaseCommand):
    help = "EduTrack uchun faqat lokal namoyish ma'lumotlarini yaratadi."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "Demo hisoblar faqat DEBUG=True lokal muhitida yaratiladi. "
                "Production serverda seed_demo ishlatmang."
            )

        admin, _ = User.objects.get_or_create(username="admin-demo", defaults={
            "email": "admin@example.test", "first_name": "EduTrack", "last_name": "Admin", "role": User.Role.ADMIN,
            "is_staff": True, "is_superuser": True,
        })
        admin.role = User.Role.ADMIN
        admin.is_staff = True
        admin.is_superuser = True
        admin.set_password("AdminDemo2026!")
        admin.save()

        teacher, _ = User.objects.get_or_create(username="teacher-demo", defaults={
            "email": "teacher@example.test", "first_name": "Malika", "last_name": "Karimova", "role": User.Role.TEACHER,
        })
        teacher.role = User.Role.TEACHER
        teacher.set_password("TeacherDemo2026!")
        teacher.save()

        student, _ = User.objects.get_or_create(username="student-demo", defaults={
            "email": "student@example.test", "first_name": "Aziz", "last_name": "Aliyev", "role": User.Role.STUDENT,
        })
        student.role = User.Role.STUDENT
        student.set_password("StudentDemo2026!")
        student.save()

        group, _ = StudyGroup.objects.get_or_create(code="IT-01", defaults={"name": "IT Foundation", "description": "Dasturlash asoslari guruhi"})
        GroupMembership.objects.get_or_create(group=group, student=student)

        math, _ = Subject.objects.get_or_create(code="MATH", defaults={"name": "Matematika", "color": "#2563eb"})
        informatics, _ = Subject.objects.get_or_create(code="INFO", defaults={"name": "Informatika", "color": "#7c3aed"})
        for index, subject in enumerate((math, informatics)):
            teaching, _ = TeachingAssignment.objects.get_or_create(group=group, subject=subject, teacher=teacher)
            start_time = time(9, 0) if index == 0 else time(10, 30)
            end_time = time(10, 20) if index == 0 else time(11, 50)
            ScheduleEntry.objects.get_or_create(
                teaching_assignment=teaching,
                weekday=1,
                start_time=start_time,
                defaults={"end_time": end_time, "room": "204"},
            )
            if not Assignment.objects.filter(teaching_assignment=teaching).exists():
                Assignment.objects.create(
                    teaching_assignment=teaching,
                    title=f"{subject.name}: amaliy topshiriq",
                    description=f"{subject.name} bo‘yicha o‘tilgan mavzularni takrorlang va kichik amaliy ish tayyorlang. Javobingizni matn yoki fayl ko‘rinishida yuboring.",
                    due_at=timezone.now() + timedelta(days=3),
                    max_score=100,
                    created_by=teacher,
                    is_published=True,
                )

        # Add one realistic graded submission so the student dashboard is not empty.
        demo_assignment = Assignment.objects.filter(
            teaching_assignment__group=group,
            teaching_assignment__subject=informatics,
        ).first()
        if demo_assignment:
            Submission.objects.get_or_create(
                assignment=demo_assignment,
                student=student,
                defaults={
                    "answer_text": "Python dasturida print() funksiyasi matnni ekranga chiqaradi.",
                    "status": Submission.Status.GRADED,
                    "score": Decimal("92.00"),
                    "feedback": "Javob to‘g‘ri va tushunarli. Yaxshi ishlangan!",
                    "graded_by": teacher,
                    "graded_at": timezone.now(),
                },
            )

        Announcement.objects.get_or_create(title="EduTrack platformasiga xush kelibsiz", defaults={
            "body": "Bu demo e'loni. Topshiriqlar, dars jadvali va baholash bo‘limlarini sinab ko‘ring.",
            "author": admin,
            "group": group,
        })
        self.stdout.write(self.style.SUCCESS("Demo ma'lumotlari yaratildi."))
        self.stdout.write("Admin: admin-demo / AdminDemo2026!")
        self.stdout.write("Teacher: teacher-demo / TeacherDemo2026!")
        self.stdout.write("Student: student-demo / StudentDemo2026!")
        self.stdout.write(self.style.WARNING("Bu parollar faqat lokal demo uchun. Ommaviy serverda ishlatmang."))
