from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import UtilisateurChangeForm, UtilisateurCreationForm
from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    form = UtilisateurChangeForm
    add_form = UtilisateurCreationForm
    model = Utilisateur

    list_display = ("email", "numero_piece", "matricule","nom", "prenom", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("email", "numero_piece","matricule", "nom", "prenom")
    ordering = ("nom", "prenom")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Identité", {"fields": ("numero_piece", "matricule", "nom", "prenom")}),
        ("Rôle et accès", {"fields": (
            "role", "is_active", "is_staff", "is_superuser",
            "groups", "user_permissions",
        )}),
        ("Dates", {"fields": ("last_login", "date_creation")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "numero_piece", "matricule", "nom", "prenom", "role",
                       "password1", "password2"),
        }),
    )