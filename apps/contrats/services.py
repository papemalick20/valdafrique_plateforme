from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import ContratJournalier
from django.conf import settings

from apps.accounts.permissions import contrats_visibles
from apps.personnel.models import Statut


@transaction.atomic
def renouveler(contrat, motif, utilisateur):
    """Crée le contrat suivant, qui commence le lendemain de la fin du précédent."""
    if ContratJournalier.objects.filter(contrat_precedent=contrat).exists():
        raise ValidationError("Ce contrat a déjà été renouvelé.")

    nouveau = ContratJournalier(
        agent=contrat.agent,
        date_debut=contrat.date_fin + timedelta(days=1),
        contrat_precedent=contrat,
        motif_renouvellement=motif,
        cree_par=utilisateur,
    )
    nouveau.full_clean()
    nouveau.save()
    return nouveau

def creer_contrat(agent, date_debut, utilisateur):
    """Crée un contrat de 4 jours ; la date de fin est calculée automatiquement."""
    contrat = ContratJournalier(agent=agent, date_debut=date_debut, cree_par=utilisateur)
    contrat.full_clean()
    contrat.save()
    return contrat

def jours_alerte():
    """Délai d'alerte, en jours (réglable avec ALERTE_EXPIRATION_JOURS dans le fichier .env)."""
    return getattr(settings, "ALERTE_EXPIRATION_JOURS", 1)


def a_renouveler(jours=None, jour=None):
    """Contrats actifs qui se terminent aujourd'hui ou dans les `jours` prochains jours,
    sans renouvellement."""
    jours = jours_alerte() if jours is None else jours
    return (
        ContratJournalier.objects.expirent_bientot(jours=jours, jour=jour)
        .filter(agent__statut=Statut.ACTIF, renouvellement__isnull=True)
        .select_related("agent__service")
        .order_by("date_fin")
    )


def a_renouveler_pour(utilisateur, jours=None):
    """Mêmes contrats, limités à ce que l'utilisateur a le droit de voir."""
    if not utilisateur.acces_agents:
        return ContratJournalier.objects.none()
    return contrats_visibles(utilisateur, a_renouveler(jours))