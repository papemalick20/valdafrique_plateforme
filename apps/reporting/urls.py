from django.urls import path

from . import views

app_name = "reporting"

urlpatterns = [
    path("tableau-de-bord/", views.TableauDeBordView.as_view(), name="tableau_de_bord"),
    path("rapports/", views.RapportView.as_view(), name="rapport"),
    path("rapports/export/<slug:format_fichier>/", views.ExportView.as_view(), name="export"),
]