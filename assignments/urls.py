from django.urls import path
from . import views

app_name = "assignments"
urlpatterns = [
    path("", views.assignment_list_view, name="list"),
    path("create/", views.assignment_create_view, name="create"),
    path("grades/", views.grades_view, name="grades"),
    path("<int:pk>/attachment/", views.assignment_attachment_view, name="attachment"),
    path("submissions/<int:pk>/attachment/", views.submission_attachment_view, name="submission_attachment"),
    path("<int:pk>/", views.assignment_detail_view, name="detail"),
    path("submissions/", views.teacher_submissions_view, name="submissions"),
    path("submissions/<int:pk>/grade/", views.grade_submission_view, name="grade"),
]
