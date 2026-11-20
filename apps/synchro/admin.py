from django.contrib import admin

from .models import SyncLog


@admin.register(SyncLog)
class SyncLogAdmin(admin.ModelAdmin):
    list_display = ("date_execution", "source", "statut", "nb_lignes", "declencheur", "duree_secondes", "nb_crees", "nb_modifies", "nb_ignores")
    list_filter = ("statut", "declencheur")
    date_hierarchy = "date_execution"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False