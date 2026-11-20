from django.urls import path

from . import views

app_name = "synchro"

urlpatterns = [
    path("", views.SynchroListeView.as_view(), name="liste"),
    path("lancer/", views.lancer_synchro, name="lancer"),
]