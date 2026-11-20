from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.personnel.models import Statut

from .forms import ConnexionForm, InscriptionForm
from .models import Utilisateur
from .permissions import ecriture_requise
from .services import creer_compte, noms_concordent, notifier_validation


class ConnexionView(LoginView):
    template_name = "accounts/connexion.html"
    authentication_form = ConnexionForm
    redirect_authenticated_user = True


@login_required
def accueil(request):
    if request.user.role == request.user.Role.RESPONSABLE:
        return redirect("personnel:mon_espace")
    return redirect("reporting:tableau_de_bord")


def inscription(request):
    """Création de compte : nom, prénom, e-mail et mot de passe ; la fiche est retrouvée par l'e-mail."""
    if request.user.is_authenticated:
        return redirect("accueil")

    form = InscriptionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        raison = creer_compte(request, form.cleaned_data)
        if raison and settings.DEBUG:
            messages.warning(request, f"[Mode développement] Demande non enregistrée : {raison}.")
        # Même réponse dans tous les cas : on ne révèle pas ce qui existe déjà
        return redirect("inscription_envoyee")
    return render(request, "accounts/inscription.html", {"form": form})


def inscription_envoyee(request):
    return render(request, "accounts/inscription_envoyee.html")


# ---------- Validation des demandes ----------

@ecriture_requise
def comptes_a_valider(request):
    comptes = (
        Utilisateur.objects.filter(en_attente=True)
        .select_related("fiche_personnel__service").order_by("date_creation")
    )
    lignes = []
    for compte in comptes:
        fiche = getattr(compte, "fiche_personnel", None)
        lignes.append({
            "compte": compte, "fiche": fiche,
            "concordent": bool(fiche) and noms_concordent(compte, fiche),
        })
    return render(request, "accounts/comptes_a_valider.html", {"lignes": lignes})


@ecriture_requise
@require_POST
def valider_compte(request, pk):
    compte = get_object_or_404(Utilisateur, pk=pk, en_attente=True)
    with transaction.atomic():
        fiche = getattr(compte, "fiche_personnel", None)
        compte.en_attente = False
        compte.is_active = True
        if fiche:
            compte.nom, compte.prenom = fiche.nom, fiche.prenom     # le nom de la fiche fait foi
            fiche.statut = Statut.ACTIF
            fiche.save()
        compte.save(update_fields=["en_attente", "is_active", "nom", "prenom"])

    enregistrer_action(
        AuditLog.Action.MODIFICATION, request.user, compte, request=request,
        description=f"Compte validé : {compte.prenom} {compte.nom} ({compte.matricule})",
    )
    if notifier_validation(request, compte):
        messages.success(
            request,
            f"Le compte de {compte.prenom} {compte.nom} est validé ; son matricule "
            f"({compte.matricule}) lui a été envoyé par e-mail.",
        )
    else:
        messages.warning(
            request,
            f"Le compte de {compte.prenom} {compte.nom} est validé, mais l'e-mail n'a pas pu être "
            f"envoyé. Communiquez-lui son matricule de connexion : {compte.matricule}.",
        )
    return redirect("comptes_a_valider")


@ecriture_requise
@require_POST
def refuser_compte(request, pk):
    compte = get_object_or_404(Utilisateur, pk=pk, en_attente=True)
    detail = f"{compte.prenom} {compte.nom} ({compte.matricule}, {compte.email})"
    compte.delete()          # la fiche du personnel est conservée : seule la demande disparaît
    enregistrer_action(
        AuditLog.Action.DESACTIVATION, request.user, request=request,
        description=f"Demande de compte refusée : {detail}",
    )
    messages.info(request, f"La demande de {detail} a été refusée ; la fiche est conservée.")
    return redirect("comptes_a_valider")