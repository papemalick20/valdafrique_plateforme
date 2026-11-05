from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import RenouvellementStage, Stagiaire, calculer_fin_stage


@transaction.atomic
def renouveler_stage(stagiaire, duree_mois, utilisateur, motif=""):
    """Prolonge un stage : le renouvellement commence le lendemain de la fin actuelle."""
    if duree_mois not in Stagiaire.Duree.values:
        raise ValidationError("La durée doit être comprise entre 1 et 6 mois.")

    debut = stagiaire.date_fin + timedelta(days=1)
    fin = calculer_fin_stage(debut, duree_mois)

    RenouvellementStage.objects.create(
        stagiaire=stagiaire, duree_mois=duree_mois, date_debut=debut,
        date_fin=fin, motif=motif, valide_par=utilisateur,
    )
    stagiaire.date_fin = fin
    stagiaire.nb_renouvellements += 1
    stagiaire.save(update_fields=["date_fin", "nb_renouvellements", "date_modification"])
    return stagiaire