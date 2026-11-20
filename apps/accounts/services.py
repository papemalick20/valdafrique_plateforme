import unicodedata

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.personnel.models import PersonnelPermanent, Statut

from .models import Utilisateur


def _normaliser(texte):
    """Minuscules, sans accents ni espaces : « Séne  » et « sene » sont identiques."""
    texte = unicodedata.normalize("NFKD", texte or "")
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return "".join(c for c in texte.casefold() if c.isalnum())


def noms_concordent(compte, fiche):
    return (_normaliser(compte.nom) == _normaliser(fiche.nom)
            and _normaliser(compte.prenom) == _normaliser(fiche.prenom))


@transaction.atomic
def creer_compte(request, donnees):
    """Crée la demande de compte d'un personnel permanent dont la fiche existe déjà.

    La fiche est retrouvée par l'adresse e-mail. Le compte reste en attente de validation.
    Retourne None si la demande est enregistrée, sinon la raison du refus.
    """
    email = donnees["email"].strip().lower()
    fiche = PersonnelPermanent.objects.filter(email__iexact=email).first()
    if fiche is None:
        return "aucune fiche n'est enregistrée avec cette adresse e-mail"
    if fiche.statut != Statut.ACTIF:
        return "la fiche est inactive"
    if fiche.utilisateur_id:
        return "un compte existe déjà pour cette fiche"
    if Utilisateur.objects.filter(
        Q(email__iexact=email) | Q(matricule__iexact=fiche.matricule)
    ).exists():
        return "un compte existe déjà avec cet e-mail ou ce matricule"

    role = (
        Utilisateur.Role.RESPONSABLE
        if fiche.services_diriges.exists()
        else Utilisateur.Role.CONSULTATION
    )
    utilisateur = Utilisateur.objects.create_user(
        email=email, password=donnees["password1"],
        nom=donnees["nom"].strip(), prenom=donnees["prenom"].strip(),
        matricule=fiche.matricule,          # attribué par l'Administrateur, jamais saisi ici
        role=role, is_active=False, en_attente=True,
    )
    fiche.utilisateur = utilisateur
    fiche.save(update_fields=["utilisateur", "date_modification"])

    enregistrer_action(
        AuditLog.Action.CREATION, utilisateur, utilisateur, request=request,
        description="Demande de compte (en attente de validation)",
    )
    return None


def notifier_validation(request, utilisateur):
    """Envoie le matricule de connexion. Retourne True si l'e-mail est parti."""
    lien = request.build_absolute_uri(reverse("connexion"))
    envoyes = send_mail(
        subject="Votre compte Valdafrique est validé",
        message=(
            f"Bonjour {utilisateur.prenom},\n\n"
            "Votre compte sur la plateforme de gestion des personnels a été validé.\n\n"
            f"Votre matricule de connexion : {utilisateur.matricule}\n"
            f"Votre rôle : {utilisateur.get_role_display()}\n\n"
            "Connectez-vous avec ce matricule (ou votre adresse e-mail) et le mot de passe "
            f"choisi lors de la création de votre compte :\n{lien}\n"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[utilisateur.email],
        fail_silently=True,
    )
    return bool(envoyes)