from django.core.management.base import BaseCommand

from apps.organisation.models import Service

# (code, nom, code du parent, accepte des journaliers)
SERVICES = [
    ("DG", "Direction générale", None, False),
    ("COM", "Commercial", "DG", False),
    ("DU", "Direction d'usine / Pharmacien responsable", "DG", False),
    ("RH", "Ressources humaines", "DG", False),
    ("PROD", "Production", "DU", True),
    ("AQ", "Assurance qualité", "DU", False),
    ("CQ", "Contrôle qualité", "DU", False),
    ("LABO", "Laboratoire", "CQ", True),
    ("MAINT", "Maintenance", "DU", False),
    ("MAG", "Magasin", "DU", True),
    ("INFO", "Informatique", "DU", False),
    ("ACHAT", "Achat", "DU", False),
    ("COMPTA", "Comptabilité / Paie", "RH", False),
]


class Command(BaseCommand):
    help = "Charge les services de l'organigramme de Valdafrique (relançable sans doublons)."

    def handle(self, *args, **options):
        for code, nom, _, journaliers in SERVICES:
            Service.objects.update_or_create(
                code=code,
                defaults={"nom": nom, "accepte_journaliers": journaliers},
            )
        for code, _, code_parent, _ in SERVICES:
            if code_parent:
                Service.objects.filter(code=code).update(
                    parent=Service.objects.get(code=code_parent)
                )
        self.stdout.write(self.style.SUCCESS(f"{len(SERVICES)} services chargés."))