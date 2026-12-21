from django.urls import path
from . import views

urlpatterns = [
    path("topics/", views.topics),
    path("topics/<int:pk>/", views.topic_detail),
    path("quizzes/", views.create_quiz),
    path("quizzes/<int:pk>/", views.quiz_detail),
    path("quizzes/<int:pk>/submit/", views.submit_quiz),
    path("assignments/<int:pk>/comments/", views.comments),
    path("progress/", views.progress),
    path("certificates/<int:pk>/issue/", views.issue_certificate),
    path("certificates/<int:pk>/pdf/", views.certificate_pdf),
    path("preferences/", views.preferences),
    path("calendar/", views.calendar),
]
