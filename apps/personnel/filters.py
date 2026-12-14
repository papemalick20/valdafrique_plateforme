import django_filters
from django.db.models import Q

from apps.organisation.models import Service

from .models import AgentExterne, PersonnelPermanent, Religion, Sexe, Stagiaire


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
    sexe = django_filters.ChoiceFilter(choices=Sexe.choices, empty_label="Tous", label="Sexe")
    religion = django_filters.ModelChoiceFilter(queryset=Religion.objects.order_by("nom"), label="Religion")

    class Meta:
        model = PersonnelPermanent
        fields = ["statut"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        utilisateur = getattr(self.request, "user", None)
        # La religion est une donnée sensible : filtre réservé à l'Administrateur et au RH
        if utilisateur is None or not utilisateur.peut_modifier:
            self.filters.pop("religion", None)

    def recherche(self, queryset, name, valeur):
        return queryset.filter(
            Q(nom__icontains=valeur) | Q(prenom__icontains=valeur) | Q(matricule__icontains=valeur)
            | Q(fonction__icontains=valeur) | Q(grade__icontains=valeur)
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