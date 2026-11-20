def synchroniser_roles_responsables():
    """Aligne le rôle sur la désignation : responsable d'un service ⇒ « Responsable de service ».

    Seuls les rôles Consultation et Responsable sont modifiés : l'Administrateur et
    l'Agent RH ne sont jamais rétrogradés.
    """
    from apps.organisation.models import Service

    from .models import Utilisateur

    ids = set(
        Service.objects.filter(responsable__utilisateur__isnull=False)
        .values_list("responsable__utilisateur", flat=True)
    )
    Utilisateur.objects.filter(pk__in=ids, role=Utilisateur.Role.CONSULTATION).update(
        role=Utilisateur.Role.RESPONSABLE
    )
    Utilisateur.objects.filter(role=Utilisateur.Role.RESPONSABLE).exclude(pk__in=ids).update(
        role=Utilisateur.Role.CONSULTATION
    )