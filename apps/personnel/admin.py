from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import AgentExterne, PersonnelPermanent, Stagiaire


@admin.register(PersonnelPermanent)
class PersonnelPermanentAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "prenom", "matricule", "fonction", "service", "statut")
    list_filter = ("service", "statut")
    search_fields = ("nom", "prenom", "matricule")


@admin.register(AgentExterne)
class AgentExterneAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "prenom", "numero_piece", "type_agent", "service", "statut")
    list_filter = ("type_agent", "service", "statut")
    search_fields = ("nom", "prenom", "numero_piece")


@admin.register(Stagiaire)
class StagiaireAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "prenom", "email", "etablissement", "service", "date_debut", "date_fin")
    list_filter = ("service", "statut")
    search_fields = ("nom", "prenom", "email", "etablissement")