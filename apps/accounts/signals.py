from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.organisation.models import Service

from .roles import synchroniser_roles_responsables


@receiver([post_save, post_delete], sender=Service)
def aligner_roles(sender, **kwargs):
    synchroniser_roles_responsables()