from django.urls import path

from . import views

app_name = "personnel"

urlpatterns = [
    path("agents/", views.AgentListeView.as_view(), name="agent_liste"),
    path("agents/nouveau/", views.AgentCreationView.as_view(), name="agent_creation"),
    path("agents/<int:pk>/", views.AgentDetailView.as_view(), name="agent_detail"),
    path("agents/<int:pk>/modifier/", views.AgentModificationView.as_view(), name="agent_modification"),
    path("agents/<int:pk>/renouveler/", views.agent_renouveler, name="agent_renouveler"),
    path("agents/<int:pk>/promouvoir/", views.agent_promouvoir, name="agent_promouvoir"),
    path("agents/<int:pk>/statut/", views.agent_changer_statut, name="agent_statut"),

    path("permanents/", views.PermanentListeView.as_view(), name="permanent_liste"),
    path("permanents/nouveau/", views.PermanentCreationView.as_view(), name="permanent_creation"),
    path("permanents/<int:pk>/", views.PermanentDetailView.as_view(), name="permanent_detail"),
    path("permanents/<int:pk>/modifier/", views.PermanentModificationView.as_view(), name="permanent_modification"),
    path("permanents/<int:pk>/statut/", views.permanent_changer_statut, name="permanent_statut"),

    path("stagiaires/", views.StagiaireListeView.as_view(), name="stagiaire_liste"),
    path("stagiaires/nouveau/", views.StagiaireCreationView.as_view(), name="stagiaire_creation"),
    path("stagiaires/<int:pk>/", views.StagiaireDetailView.as_view(), name="stagiaire_detail"),
    path("stagiaires/<int:pk>/modifier/", views.StagiaireModificationView.as_view(), name="stagiaire_modification"),
    path("stagiaires/<int:pk>/statut/", views.stagiaire_changer_statut, name="stagiaire_statut"),
    path("stagiaires/<int:pk>/renouveler/", views.stagiaire_renouveler, name="stagiaire_renouveler"),
    path("mon-espace/", views.MonEspaceView.as_view(), name="mon_espace"),

    path("religions/", views.ReligionListeView.as_view(), name="religion_liste"),
    path("religions/nouvelle/", views.ReligionCreationView.as_view(), name="religion_creation"),
    path("religions/<int:pk>/modifier/", views.ReligionModificationView.as_view(), name="religion_modification"),
    path("religions/<int:pk>/actif/", views.religion_changer_actif, name="religion_actif"),
    path("permanents/export/<slug:format_fichier>/", views.PermanentExportView.as_view(), name="permanent_export"),
]