from django.db import transaction
from django.utils import timezone

from apps.personnel.models import Stagiaire, Statut

from .models import Utilisateur
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def envoyer_lien_activation(request, utilisateur):
    uid = urlsafe_base64_encode(force_bytes(utilisateur.pk))
    token = default_token_generator.make_token(utilisateur)
    lien = request.build_absolute_uri(reverse("activation", args=[uid, token]))
    send_mail(
        subject="Activation de votre compte – Valdafrique",
        message=(
            f"Bonjour {utilisateur.prenom},\n\n"
            "Pour activer votre compte sur la plateforme de gestion des personnels, "
            f"cliquez sur ce lien :\n{lien}\n\n"
            "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[utilisateur.email],
    )

@transaction.atomic
def inscrire_stagiaire(request, donnees):
    """Crée le compte et la fiche du stagiaire en une seule opération.

    Retourne None si tout s'est bien passé, sinon la raison du refus.
    Si l'envoi de l'e-mail échoue, tout est annulé (rien n'est enregistré).
    """
    email = donnees["email"]

    if Utilisateur.objects.filter(email__iexact=email).exists():
        return "un utilisateur existe déjà avec cette adresse"

    fiche = Stagiaire.objects.filter(email__iexact=email).first()
    if fiche is not None:
        # Fiche déjà créée par le RH : on y rattache le compte
        if fiche.utilisateur_id:
            return "la fiche a déjà un compte"
        if fiche.statut != Statut.ACTIF or (
            fiche.date_fin and fiche.date_fin < timezone.localdate()
        ):
            return "la fiche est inactive ou le stage est terminé"
        nom, prenom = fiche.nom, fiche.prenom
    else:
        nom, prenom = donnees["nom"], donnees["prenom"]

    utilisateur = Utilisateur.objects.create_user(
        email=email,
        password=donnees["password1"],
        nom=nom,
        prenom=prenom,
        role=Utilisateur.Role.STAGIAIRE,
        is_active=False,   # activé après clic sur le lien reçu par e-mail
    )

    if fiche is None:
        fiche = Stagiaire(
            nom=nom,
            prenom=prenom,
            email=email,
            etablissement=donnees["etablissement"],
            service=donnees["service"],
            duree_mois=donnees["duree_mois"],
            statut=Statut.INACTIF,   # devient Actif à l'activation du compte
        )
    fiche.utilisateur = utilisateur
    fiche.save()

    envoyer_lien_activation(request, utilisateur)
    return None