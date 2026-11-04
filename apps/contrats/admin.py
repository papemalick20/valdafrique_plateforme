from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import ContratJournalier


@admin.register(ContratJournalier)
class ContratJournalierAdmin(SimpleHistoryAdmin):
    list_display = ("agent", "date_debut", "date_fin", "nb_jours_effectues",
                    "nb_heures_sup", "statut_affiche", "contrat_precedent")
    list_filter = ("agent__service", "date_debut")
    search_fields = ("agent__nom", "agent__prenom", "agent__numero_piece")
    date_hierarchy = "date_debut"
    autocomplete_fields = ()

    @admin.display(description="statut")
    def statut_affiche(self, obj):
        return obj.statut