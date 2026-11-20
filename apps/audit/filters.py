import django_filters
from django import forms
from django.db.models import Q

from .models import AuditLog


def _widget_date():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class AuditLogFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="recherche", label="Recherche")
    action = django_filters.ChoiceFilter(
        choices=AuditLog.Action.choices, empty_label="Toutes", label="Action"
    )
    du = django_filters.DateFilter(
        field_name="date", lookup_expr="date__gte", label="Du", widget=_widget_date()
    )
    au = django_filters.DateFilter(
        field_name="date", lookup_expr="date__lte", label="Au", widget=_widget_date()
    )

    class Meta:
        model = AuditLog
        fields = []

    def recherche(self, queryset, name, valeur):
        return queryset.filter(
            Q(utilisateur_email__icontains=valeur) | Q(description__icontains=valeur)
            | Q(entite_type__icontains=valeur) | Q(entite_id__icontains=valeur)
        )