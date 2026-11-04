from .models import AuditLog


def adresse_ip(request):
    if request is None:
        return None
    transfere = request.META.get("HTTP_X_FORWARDED_FOR")
    if transfere:
        return transfere.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def enregistrer_action(action, utilisateur=None, objet=None, description="", request=None, email=""):
    """Ajoute une ligne au journal d'audit.

    Exemple : enregistrer_action(AuditLog.Action.RENOUVELLEMENT, request.user, contrat, request=request)
    """
    if utilisateur is None and request is not None and request.user.is_authenticated:
        utilisateur = request.user
    return AuditLog.objects.create(
        utilisateur=utilisateur,
        utilisateur_email=email or (utilisateur.email if utilisateur else ""),
        action=action,
        entite_type=objet._meta.label if objet is not None else "",
        entite_id=str(objet.pk) if objet is not None and objet.pk else "",
        description=description or (str(objet) if objet is not None else ""),
        adresse_ip=adresse_ip(request),
    )