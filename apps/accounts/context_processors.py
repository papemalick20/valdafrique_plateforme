from .models import Utilisateur


def comptes_en_attente(request):
    utilisateur = getattr(request, "user", None)
    if utilisateur is not None and utilisateur.is_authenticated and utilisateur.peut_modifier:
        return {"nb_comptes_en_attente": Utilisateur.objects.filter(en_attente=True).count()}
    return {}