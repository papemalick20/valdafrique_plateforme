from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.core.exceptions import PermissionDenied
from django.urls import reverse_lazy
from .forms import ConnexionForm, InscriptionForm, MotDePasseOublieForm
from .permissions import ecriture_requise, peut_reinitialiser, services_geres

from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.personnel.models import Statut

from .forms import ConnexionForm, InscriptionForm
from .models import Utilisateur
from .permissions import ecriture_requise
from .services import (
    creer_compte, demander_reinitialisation, noms_concordent, notifier_validation,
    reinitialiser, trouver_compte,
)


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

# ---------- Mot de passe oublié ----------

def mot_de_passe_oublie(request):
    if request.user.is_authenticated:
        return redirect("accueil")
    form = MotDePasseOublieForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        demander_reinitialisation(form.cleaned_data["identifiant"])
        return redirect("mot_de_passe_oublie_envoye")     # même réponse dans tous les cas
    return render(request, "accounts/mot_de_passe_oublie.html", {"form": form})


def mot_de_passe_oublie_envoye(request):
    return render(request, "accounts/mot_de_passe_oublie_envoye.html")


class ChangerMotDePasseView(PasswordChangeView):
    template_name = "accounts/changer_mot_de_passe.html"
    success_url = reverse_lazy("accueil")

    def form_valid(self, form):
        reponse = super().form_valid(form)
        utilisateur = self.request.user
        if utilisateur.doit_changer_mot_de_passe:
            utilisateur.doit_changer_mot_de_passe = False
            utilisateur.save(update_fields=["doit_changer_mot_de_passe"])
        enregistrer_action(
            AuditLog.Action.MODIFICATION, utilisateur, utilisateur, request=self.request,
            description="Mot de passe changé par l'utilisateur",
        )
        messages.success(self.request, "Votre mot de passe a été modifié.")
        return reponse


# ---------- Réinitialisation par l'Administrateur ou le RH ----------

@ecriture_requise
def reinitialisations(request):
    demandes = Utilisateur.objects.filter(
        reinitialisation_demandee__isnull=False, is_active=True
    ).order_by("reinitialisation_demandee")
    lignes = [{"compte": c, "autorise": peut_reinitialiser(request.user, c)} for c in demandes]
    return render(request, "accounts/reinitialisations.html", {"lignes": lignes})


@ecriture_requise
@require_POST
def reinitialiser_compte(request, pk=None):
    if pk is None:      # saisie directe d'un matricule ou d'un e-mail
        compte = trouver_compte(request.POST.get("identifiant"))
        if compte is None or not compte.is_active or compte.en_attente:
            messages.error(request, "Aucun compte actif ne correspond à cet identifiant.")
            return redirect("reinitialisations")
    else:
        compte = get_object_or_404(Utilisateur, pk=pk, is_active=True)

    if compte.pk == request.user.pk:
        messages.error(request, "Pour votre propre compte, utilisez « Changer mon mot de passe ».")
        return redirect("reinitialisations")
    if not peut_reinitialiser(request.user, compte):
        raise PermissionDenied

    mot_de_passe, envoye = reinitialiser(request, compte, request.user)
    suite = ("Un e-mail lui a aussi été envoyé." if envoye
             else "Aucun e-mail n'a pu être envoyé : communiquez-le lui directement.")
    messages.warning(
        request,
        f"Mot de passe temporaire de {compte.prenom} {compte.nom} ({compte.matricule or compte.email}) : "
        f"{mot_de_passe}. Il ne sera plus affiché ; la personne devra le changer à sa prochaine "
        f"connexion. {suite}",
    )
    return redirect("reinitialisations")

# ---------- Profil de l'utilisateur connecté ----------

@login_required
def profil(request):
    utilisateur = request.user
    return render(request, "accounts/profil.html", {
        "fiche": getattr(utilisateur, "fiche_personnel", None),
        "services": services_geres(utilisateur).order_by("nom"),
        "activite": AuditLog.objects.filter(utilisateur=utilisateur).order_by("-date")[:10],
    })