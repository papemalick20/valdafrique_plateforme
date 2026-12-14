from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, UserChangeForm, UserCreationForm
from django.core.exceptions import ValidationError
from apps.organisation.models import Service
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

    def clean(self):
        try:
            donnees = super().clean()
        except forms.ValidationError:
            identifiant = (self.cleaned_data.get("username") or "").strip()
            mot_de_passe = self.cleaned_data.get("password")
            if identifiant and mot_de_passe:
                champ = "email__iexact" if "@" in identifiant else "matricule__iexact"
                compte = Utilisateur.objects.filter(**{champ: identifiant}, en_attente=True).first()
                if compte and compte.check_password(mot_de_passe):
                    raise forms.ValidationError(
                        "Votre demande de compte est en attente de validation par le service RH "
                        "ou l'Administrateur.",
                        code="en_attente",
                    )
            raise

        utilisateur = self.get_user()
        if utilisateur and getattr(utilisateur, "en_attente", False):
            raise forms.ValidationError(
                "Votre demande de compte est en attente de validation par le service RH "
                "ou l'Administrateur.",
                code="en_attente",
            )
        return donnees
    
class InscriptionForm(forms.Form):
    nom = forms.CharField(label="Nom", max_length=100)
    prenom = forms.CharField(label="Prénom", max_length=100)
    email = forms.EmailField(
        label="Adresse e-mail",
        help_text="L'adresse enregistrée par l'administration sur votre fiche.",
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
        
class MotDePasseOublieForm(forms.Form):
    identifiant = forms.CharField(label="Matricule ou adresse e-mail")