from .services import a_renouveler_pour


def alertes_contrats(request):
    utilisateur = getattr(request, "user", None)
    if utilisateur is None or not utilisateur.is_authenticated:
        return {}
    return {"nb_contrats_a_renouveler": a_renouveler_pour(utilisateur).count()}