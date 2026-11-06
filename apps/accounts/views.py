from smtplib import SMTPException

from django.conf import settings
#from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode

from apps.personnel.models import Stagiaire, Statut

from .forms import ConnexionForm, InscriptionStagiaireForm
from .models import Utilisateur
from .services import envoyer_lien_activation
from .services import inscrire_stagiaire


class ConnexionView(LoginView):
    template_name = "accounts/connexion.html"
    authentication_form = ConnexionForm
    redirect_authenticated_user = True


@login_required
def accueil(request):
    if request.user.est_stagiaire:
        return redirect("ma_fiche")
    return render(request, "accounts/accueil.html")


def inscription(request):
    """Création de compte du stagiaire : la fiche de stage est créée en même temps."""
    if request.user.is_authenticated:
        return redirect("accueil")

    form = InscriptionStagiaireForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            raison = inscrire_stagiaire(request, form.cleaned_data)
        except (SMTPException, OSError):
            messages.error(
                request,
                "L'envoi de l'e-mail a échoué. Réessayez plus tard ou contactez le service RH.",
            )
            return render(request, "accounts/inscription.html", {"form": form})

        if raison and settings.DEBUG:
            messages.warning(request, f"[Mode développement] Compte non créé : {raison}.")
        # Même réponse en production dans tous les cas : on ne révèle pas si l'adresse est connue
        return redirect("inscription_envoyee")
    return render(request, "accounts/inscription.html", {"form": form})


def inscription_envoyee(request):
    return render(request, "accounts/inscription_envoyee.html")


def activation(request, uidb64, token):
    try:
        utilisateur = Utilisateur.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, Utilisateur.DoesNotExist):
        utilisateur = None

    if (
        utilisateur
        and utilisateur.est_stagiaire
        and default_token_generator.check_token(utilisateur, token)
    ):
        if not utilisateur.is_active:
            utilisateur.is_active = True
            utilisateur.save(update_fields=["is_active"])
                # La fiche du stagiaire devient active en même temps que son compte
            fiche = getattr(utilisateur, "fiche_stagiaire", None)
            if fiche and fiche.statut != Statut.ACTIF:
                fiche.statut = Statut.ACTIF
                fiche.save()
            messages.success(request, "Votre compte est activé. Vous pouvez vous connecter.")
            return redirect("connexion")
        return render(request, "accounts/activation_invalide.html", status=400)


@login_required
def ma_fiche(request):
    if not request.user.est_stagiaire:
        return redirect("accueil")
    fiche = getattr(request.user, "fiche_stagiaire", None)
    return render(request, "accounts/ma_fiche.html", {"fiche": fiche})