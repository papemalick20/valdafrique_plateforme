from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import PersonnelPermanent


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def relier_compte_et_fiche(sender, instance, **kwargs):
    """Relie un compte à la fiche de personnel permanent qui porte le même matricule."""
    if not instance.matricule:
        return
    reliees = PersonnelPermanent.objects.filter(
        matricule=instance.matricule, utilisateur__isnull=True
    ).update(utilisateur=instance)
    if reliees:
        from apps.accounts.roles import synchroniser_roles_responsables
        synchroniser_roles_responsables()