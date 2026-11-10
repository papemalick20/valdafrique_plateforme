import django_filters
from django.db.models import Q

from apps.organisation.models import Service

from .models import AgentExterne, PersonnelPermanent, Stagiaire


class AgentExterneFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="recherche", label="Recherche")
    service = django_filters.ModelChoiceFilter(
        queryset=Service.objects.filter(accepte_journaliers=True).order_by("nom"),
        label="Service",
    )

    class Meta:
        model = AgentExterne
        fields = ["type_agent", "statut"]

    def recherche(self, queryset, name, valeur):
        return queryset.filter(
            Q(nom__icontains=valeur)
            | Q(prenom__icontains=valeur)
            | Q(numero_piece__icontains=valeur)
        )

class PersonnelPermanentFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="recherche", label="Recherche")
    service = django_filters.ModelChoiceFilter(
        queryset=Service.objects.filter(actif=True).order_by("nom"), label="Service"
    )

    class Meta:
        model = PersonnelPermanent
        fields = ["statut"]

    def recherche(self, queryset, name, valeur):
        return queryset.filter(
            Q(nom__icontains=valeur) | Q(prenom__icontains=valeur)
            | Q(matricule__icontains=valeur) | Q(fonction__icontains=valeur)
        )


class StagiaireFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="recherche", label="Recherche")
    service = django_filters.ModelChoiceFilter(
        queryset=Service.objects.filter(actif=True).order_by("nom"), label="Service"
    )

    class Meta:
        model = Stagiaire
        fields = ["duree_mois", "statut"]

    def recherche(self, queryset, name, valeur):
        return queryset.filter(
            Q(nom__icontains=valeur) | Q(prenom__icontains=valeur)
            | Q(email__icontains=valeur) | Q(etablissement__icontains=valeur)
        )