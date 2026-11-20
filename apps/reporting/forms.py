from django import forms
from django.core.exceptions import ValidationError

from apps.organisation.models import Service
from apps.personnel.models import Statut

from .rapports import CHOIX, JOURNALIERS, PERMANENTS


def _champ_date(libelle):
    return forms.DateField(
        label=libelle, required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )


class RapportForm(forms.Form):
    type = forms.ChoiceField(label="Type de personnel", choices=CHOIX, initial=JOURNALIERS)
    date_debut = _champ_date("Du")
    date_fin = _champ_date("Au")
    service = forms.ModelChoiceField(
        label="Service", required=False, empty_label="Tous les services",
        queryset=Service.objects.filter(actif=True).order_by("nom"),
    )
    statut = forms.ChoiceField(
        label="Statut", required=False, choices=[("", "Tous")] + list(Statut.choices)
    )
    

    def __init__(self, *args, utilisateur=None, **kwargs):
        super().__init__(*args, **kwargs)
        if utilisateur is not None and utilisateur.role == utilisateur.Role.RESPONSABLE:
           self.fields["type"].choices = [c for c in CHOIX if c[0] != PERMANENTS]

    def clean(self):
        donnees = super().clean()
        debut, fin = donnees.get("date_debut"), donnees.get("date_fin")
        if debut and fin and fin < debut:
            raise ValidationError("La date de fin ne peut pas précéder la date de début.")
        return donnees
