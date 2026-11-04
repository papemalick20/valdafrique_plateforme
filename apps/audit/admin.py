from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("date", "utilisateur_email", "action", "entite_type", "entite_id", "adresse_ip")
    list_filter = ("action", "date")
    search_fields = ("utilisateur_email", "entite_type", "entite_id", "description")
    date_hierarchy = "date"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False