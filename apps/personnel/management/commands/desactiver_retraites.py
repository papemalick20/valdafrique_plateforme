from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.personnel.models import PersonnelPermanent


class Command(BaseCommand):
    help = "Désactive automatiquement les permanents ayant atteint l'âge de 60 ans."

    def handle(self, *args, **options):
        today = timezone.localdate()
        try:
            date_limite = today.replace(year=today.year - 60)
        except ValueError:
            date_limite = today.replace(year=today.year - 60, day=28)

        agents = PersonnelPermanent.objects.filter(
            statut='ACTIF',
            date_naissance__isnull=False,
            date_naissance__lte=date_limite,
        )

        count = 0
        for agent in agents:
            agent.statut = 'INACTIF'  # vérifie si ta valeur exacte est 'INACTIF' ou 'RETRAITE'
            agent.save()
            if agent.utilisateur and agent.utilisateur.is_active:
                agent.utilisateur.is_active = False
                agent.utilisateur.save(update_fields=['is_active'])
            count += 1
            self.stdout.write(f"Désactivé : {agent.matricule} - {agent.nom} {agent.prenom}")