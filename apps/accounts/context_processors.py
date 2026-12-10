from django.urls import reverse

from .models import Utilisateur


def _s(nombre):
    return "s" if nombre > 1 else ""


def comptes_en_attente(request):
    utilisateur = getattr(request, "user", None)
    if utilisateur is None or not utilisateur.is_authenticated:
        return {}

    from apps.contrats.services import a_renouveler_pour

    contexte, notifications = {}, []

    if utilisateur.peut_modifier:
        nb_comptes = Utilisateur.objects.filter(en_attente=True).count()
        nb_reinit = Utilisateur.objects.filter(
            reinitialisation_demandee__isnull=False, is_active=True
        ).count()
        contexte["nb_comptes_en_attente"] = nb_comptes
        contexte["nb_reinitialisations"] = nb_reinit
        if nb_comptes:
            notifications.append({
                "icone": "bi-person-plus", "couleur": "bleu", "nombre": nb_comptes,
                "texte": f"{nb_comptes} demande{_s(nb_comptes)} de compte à valider",
                "url": reverse("comptes_a_valider"),
            })
        if nb_reinit:
            notifications.append({
                "icone": "bi-key", "couleur": "violet", "nombre": nb_reinit,
                "texte": f"{nb_reinit} demande{_s(nb_reinit)} de réinitialisation de mot de passe",
                "url": reverse("reinitialisations"),
            })

    nb_contrats = a_renouveler_pour(utilisateur).count()
    contexte["nb_contrats_a_renouveler"] = nb_contrats
    if nb_contrats:
        notifications.append({
            "icone": "bi-hourglass-split", "couleur": "ambre", "nombre": nb_contrats,
            "texte": f"{nb_contrats} contrat{_s(nb_contrats)} journalier{_s(nb_contrats)} à renouveler",
            "url": reverse("contrats:liste") + "?situation=bientot",
        })

    contexte["notifications"] = notifications
    contexte["nb_notifications"] = sum(n["nombre"] for n in notifications)
    return contexte