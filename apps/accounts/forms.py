from apps.organisation.models import Service
from apps.personnel.models import Stagiaire
from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm, UserCreationForm
from django.core.exceptions import ValidationError

from .models import Utilisateur


# --- Administration Django ---

class UtilisateurCreationForm(UserCreationForm):
    class Meta:
        model = Utilisateur
        fields = ("email", "matricule", "nom", "prenom", "role")


class UtilisateurChangeForm(UserChangeForm):
    class Meta:
        model = Utilisateur
        fields = "__all__"


# --- Écrans de la plateforme ---

class ConnexionForm(AuthenticationForm):
    username = forms.CharField(
        label="Matricule ou adresse e-mail",
        widget=forms.TextInput(attrs={"autofocus": True}),
    )
    error_messages = {
        "invalid_login": "Identifiant ou mot de passe incorrect, ou compte non activé.",
        "inactive": "Ce compte n'est pas activé.",
    }


class InscriptionStagiaireForm(forms.Form):
    nom = forms.CharField(label="Nom", max_length=100)
    prenom = forms.CharField(label="Prénom", max_length=100)
    email = forms.EmailField(label="Adresse e-mail")
    etablissement = forms.CharField(label="Établissement", max_length=200)
    service = forms.ModelChoiceField(
        label="Service d'affectation",
        queryset=Service.objects.filter(actif=True).order_by("nom"),
    )
    duree_mois = forms.TypedChoiceField(
        label="Durée du stage", choices=Stagiaire.Duree.choices, coerce=int
    )
    password1 = forms.CharField(
        label="Mot de passe", strip=False, widget=forms.PasswordInput,
        help_text="8 caractères minimum, pas uniquement des chiffres.",
    )
    password2 = forms.CharField(
        label="Confirmation du mot de passe", strip=False, widget=forms.PasswordInput
    )

    def clean(self):
        donnees = super().clean()
        mdp1, mdp2 = donnees.get("password1"), donnees.get("password2")
        if mdp1 and mdp2:
            if mdp1 != mdp2:
                raise ValidationError("Les deux mots de passe ne sont pas identiques.")
            password_validation.validate_password(mdp1)
        return donnees