from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .models import AuditLog
from .services import enregistrer_action


@receiver(user_logged_in)
def trace_connexion(sender, request, user, **kwargs):
    enregistrer_action(AuditLog.Action.CONNEXION, user, request=request)


@receiver(user_logged_out)
def trace_deconnexion(sender, request, user, **kwargs):
    if user is not None:
        enregistrer_action(AuditLog.Action.DECONNEXION, user, request=request)


@receiver(user_login_failed)
def trace_echec(sender, credentials, request=None, **kwargs):
    email = credentials.get("username") or credentials.get("email") or ""
    enregistrer_action(
        AuditLog.Action.ECHEC_CONNEXION, request=request, email=email,
        description="Tentative de connexion échouée",
    )