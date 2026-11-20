from django.contrib import admin

from .models import Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("nom", "code", "parent", "responsable", "accepte_journaliers", "actif")
    list_filter = ("accepte_journaliers", "actif", "parent")
    search_fields = ("nom", "code", "responsable__nom", "responsable__prenom")
    autocomplete_fields = ("responsable",)