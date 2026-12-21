from django.urls import path
from . import views

app_name = "academics"
urlpatterns = [
    path("courses/", views.courses_view, name="courses"),
    path("schedule/", views.schedule_view, name="schedule"),
    path("materials/", views.materials_view, name="materials"),
    path("materials/<int:pk>/download/", views.material_download_view, name="material_download"),
    path("materials/add/", views.material_create_view, name="material_create"),
    path("announcements/", views.announcements_view, name="announcements"),
    path("announcements/add/", views.announcement_create_view, name="announcement_create"),
]
