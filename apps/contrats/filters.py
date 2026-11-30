from datetime import timedelta

import django_filters
from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.accounts.permissions import services_geres
from apps.organisation.models import Service

from .models import ContratJournalier
from .services import jours_alerte


def _widget_date():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class ContratFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="recherche", label="Recherche")
    service = django_filters.ModelChoiceFilter(
        field_name="agent__service",
        queryset=Service.objects.filter(accepte_journaliers=True).order_by("nom"),
        label="Service",
    )
    situation = django_filters.ChoiceFilter(
        choices=[
            ("bientot", "À renouveler (fin proche)"),
            ("en_cours", "En cours"),
            ("a_venir", "À venir"),
            ("expire", "Expiré"),
        ],
        method="filtrer_situation", label="Situation", empty_label="Toutes",
    )
    du = django_filters.DateFilter(
        field_name="date_fin", lookup_expr="gte", label="Du", widget=_widget_date()
    )
    au = django_filters.DateFilter(
        field_name="date_debut", lookup_expr="lte", label="Au", widget=_widget_date()
    )
    mes_services = django_filters.BooleanFilter(
        method="filtrer_mes_services", label="Mes services seulement", widget=forms.CheckboxInput
    )

    class Meta:
        model = ContratJournalier
        fields = []

    def recherche(self, queryset, name, valeur):
        return queryset.filter(
            Q(agent__nom__icontains=valeur) | Q(agent__prenom__icontains=valeur)
            | Q(agent__numero_piece__icontains=valeur)
        )

    def filtrer_situation(self, queryset, name, valeur):
        jour = timezone.localdate()
        if valeur == "bientot":
            return queryset.filter(
                date_fin__gte=jour, date_fin__lte=jour + timedelta(days=jours_alerte()),
                renouvellement__isnull=True, agent__statut="ACTIF",
            )
        if valeur == "en_cours":
            return queryset.filter(date_debut__lte=jour, date_fin__gte=jour)
        if valeur == "a_venir":
            return queryset.filter(date_debut__gt=jour)
        if valeur == "expire":
            return queryset.filter(date_fin__lt=jour)
        return queryset

    def filtrer_mes_services(self, queryset, name, valeur):
        if not valeur:
            return queryset
        return queryset.filter(agent__service__in=services_geres(self.request.user))