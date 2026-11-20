from django.urls import path

from . import views

app_name = "contrats"

urlpatterns = [
    path("", views.ContratListeView.as_view(), name="liste"),
    path("<int:pk>/pointage/", views.contrat_pointage, name="pointage"),
]