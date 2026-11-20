from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("", views.AuditListeView.as_view(), name="liste"),
]