from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import AgentExterne, PersonnelPermanent,RenouvellementStage, Stagiaire
from .models import Religion


@admin.register(PersonnelPermanent)
class PersonnelPermanentAdmin(SimpleHistoryAdmin):
    list_display = (
        "nom",
        "prenom",
        "matricule",
        "email",
        "fonction",
        "service",
        "presence",
        "carriere",
        "statut",
    )
    list_filter = ("service", "statut")
    search_fields = ("nom", "prenom", "matricule", "email")
    readonly_fields = ("presence", "carriere", "age", "carriere_restante")


@admin.register(AgentExterne)
class AgentExterneAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "prenom", "numero_piece", "type_agent", "service", "statut")
    list_filter = ("type_agent", "service", "statut")
    search_fields = ("nom", "prenom", "numero_piece")
    readonly_fields = ("cree_par",)

class RenouvellementStageInline(admin.TabularInline):
    model = RenouvellementStage
    extra = 0
    can_delete = False
    readonly_fields = ("duree_mois", "date_debut", "date_fin", "motif", "valide_par")

    def has_add_permission(self, request, obj=None):
        return False

@admin.register(Stagiaire)
class StagiaireAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "prenom", "email", "etablissement", "service",
                    "duree_mois", "date_debut", "date_fin", "situation")
    list_filter = ("service", "duree_mois", "statut")
    search_fields = ("nom", "prenom", "email", "etablissement")
    readonly_fields = ("date_fin", "nb_renouvellements", "cree_par")
    inlines = [RenouvellementStageInline]


@admin.register(Religion)
class ReligionAdmin(SimpleHistoryAdmin):
    list_display = ("nom", "actif", "date_creation")
    list_filter = ("actif",)
    search_fields = ("nom",)