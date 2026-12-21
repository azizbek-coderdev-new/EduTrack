from django.contrib import admin
from django.urls import include, path
from api.views import frontend_app

urlpatterns = [
    path("", frontend_app, name="home"),
    path("api/v1/", include("api.urls")),
    path("accounts/", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("academics/", include("academics.urls")),
    path("assignments/", include("assignments.urls")),
    path("control-room/", admin.site.urls),
]

