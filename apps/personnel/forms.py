from django import forms
from django.utils import timezone
from django.db.models import Q
from apps.accounts.permissions import services_agents, services_stagiaires
from apps.organisation.models import Service

from .models import AgentExterne, PersonnelPermanent, Stagiaire, Religion
import math


class AgentExterneForm(forms.ModelForm):
    date_debut = forms.DateField(
        label="Date de début",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    class Meta:
        model = AgentExterne
        fields = ["nom", "prenom", "numero_piece", "type_agent", "service", "date_debut", "societe"]
        labels = {"type_agent": "Type d'agent"}
        help_texts = {
            "type_agent": "Un journalier reçoit un contrat de 4 jours ; un prestataire n'est pas limité dans le temps.",
            "societe": "Facultatif, pour les prestataires.",
        }

    def __init__(self, *args, utilisateur=None, **kwargs):
        super().__init__(*args, **kwargs)

    # Seuls les services qui acceptent des journaliers, et que l'utilisateur peut gérer
        if utilisateur is not None:
            services = services_agents(utilisateur)
        else:
            services = Service.objects.filter(accepte_journaliers=True, actif=True)
        services = services.order_by("nom")
        self.fields["service"].queryset = services
        self.fields["service"].label = "Service d'affectation"

        if self.instance.pk:
            # Le type se change par « Promouvoir », la date de début d'un journalier par son contrat
            self.fields["type_agent"].disabled = True
            if self.instance.type_agent == AgentExterne.TypeAgent.JOURNALIER:
                self.fields["date_debut"].disabled = True

        elif utilisateur is not None and not utilisateur.peut_modifier:
            # Un responsable crée des journaliers ; les prestataires sont réservés au RH et à l'Administrateur
            self.fields["type_agent"].choices = [
                (AgentExterne.TypeAgent.JOURNALIER, "Journalier")
            ]
        # Son propre service est affiché d'office
            propres = list(services)
            if propres:
                self.fields["service"].empty_label = None
                self.initial["service"] = propres[0].pk          # et non self.fields[...].initial
                if len(propres) == 1:
                    self.fields["service"].disabled = True
                    self.fields["service"].help_text = "Votre service."


SECTIONS_PERMANENT = [
    ("Identité", ["nom", "prenom", "sexe", "date_naissance", "lieu_naissance",
                  "situation_familiale", "nombre_enfants", "religion"]),
    ("Emploi", ["matricule", "fonction", "grade", "niveau", "service", "type_remuneration",
                "date_entree", "date_fin_exoneration", "presence"]),
    ("Contact et carrière", ["email", "carriere"]),
]


class PersonnelPermanentForm(forms.ModelForm):
    class Meta:
        model = PersonnelPermanent
        fields = [champ for _, champs in SECTIONS_PERMANENT for champ in champs]
        labels = {"fonction": "Poste", "service": "Département / service"}
        widgets = {
            "date_naissance": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "date_entree": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "date_fin_exoneration": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "carriere": forms.Textarea(attrs={"rows": 3}),
            'grade': forms.Select(attrs={'class': 'form-select'}),
            'niveau': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = False            # seuls ceux qui ont un compte en ont besoin
        self.fields["email"].help_text = "Nécessaire seulement pour que la personne puisse créer son compte."
        self.fields["service"].queryset = Service.objects.filter(actif=True).order_by("nom")
        self.fields["religion"].queryset = Religion.objects.filter(
            Q(actif=True) | Q(pk=self.instance.religion_id)
        ).order_by("nom")

    def sections_champs(self):
        """[(titre, [champs], nombre de lignes)] pour l'affichage en sections."""
        return [
            (titre, [self[nom] for nom in noms], math.ceil(len(noms) / 2))
            for titre, noms in SECTIONS_PERMANENT
        ]


class ReligionForm(forms.ModelForm):
    class Meta:
        model = Religion
        fields = ["nom", "actif"]
        labels = {"nom": "Religion", "actif": "Active"}

    def clean_nom(self):
        nom = (self.cleaned_data["nom"] or "").strip()
        if Religion.objects.filter(nom__iexact=nom).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Cette religion existe déjà.")
        return nom


class StagiaireForm(forms.ModelForm):
    date_debut = forms.DateField(
        label="Début du stage",
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    class Meta:
        model = Stagiaire
        fields = ["nom", "prenom", "email", "etablissement", "service", "duree_mois", "date_debut"]

    def __init__(self, *args, utilisateur=None, **kwargs):
        super().__init__(*args, **kwargs)
        if utilisateur is not None:
            services = services_stagiaires(utilisateur)
        else:
            services = Service.objects.filter(actif=True)
        self.fields["service"].queryset = services.order_by("nom")
        self.fields["service"].label = "Service d'affectation"
        if self.instance.pk:
            # Après la création, on prolonge un stage avec « Renouveler »
            self.fields["duree_mois"].disabled = True
            self.fields["date_debut"].disabled = True