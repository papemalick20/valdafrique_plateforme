from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import ContratJournalier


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