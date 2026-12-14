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

@receiver(post_save, sender=PersonnelPermanent)
def synchroniser_identite_du_compte(sender, instance, **kwargs):
    """Le nom, le prénom et le matricule du compte suivent toujours ceux de la fiche."""
    if not instance.utilisateur_id:
        return
    from django.contrib.auth import get_user_model

    Compte = get_user_model()
    valeurs = {"nom": instance.nom, "prenom": instance.prenom}
    libre = not Compte.objects.filter(matricule__iexact=instance.matricule).exclude(
        pk=instance.utilisateur_id
    ).exists()
    if instance.matricule and libre:
        valeurs["matricule"] = instance.matricule
    Compte.objects.filter(pk=instance.utilisateur_id).update(**valeurs)