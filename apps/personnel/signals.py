from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import PersonnelPermanent, Stagiaire


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def relier_compte_et_fiche(sender, instance, **kwargs):
    """Relie un compte à la fiche qui porte le même e-mail (stagiaire) ou le même matricule."""
    if instance.role == "STAGIAIRE":
        Stagiaire.objects.filter(
            email__iexact=instance.email, utilisateur__isnull=True
        ).update(utilisateur=instance)
    elif instance.matricule:
        PersonnelPermanent.objects.filter(
            matricule=instance.matricule, utilisateur__isnull=True
        ).update(utilisateur=instance)