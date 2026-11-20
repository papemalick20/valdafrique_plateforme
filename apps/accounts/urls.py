from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", LogoutView.as_view(), name="deconnexion"),
    path("inscription/", views.inscription, name="inscription"),
    path("inscription/envoyee/", views.inscription_envoyee, name="inscription_envoyee"),
    path("comptes/a-valider/", views.comptes_a_valider, name="comptes_a_valider"),
    path("comptes/<int:pk>/valider/", views.valider_compte, name="valider_compte"),
    path("comptes/<int:pk>/refuser/", views.refuser_compte, name="refuser_compte"),
]