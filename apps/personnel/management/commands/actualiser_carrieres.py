from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.personnel.models import PersonnelPermanent


class Command(BaseCommand):
    help = "Recalcule presence, carriere (60 - age) et le statut INACTIF a 60 ans."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Affiche les modifications prevues sans rien enregistrer.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        aujourdhui = timezone.localdate()
        modifies = 0

        for p in PersonnelPermanent.objects.select_related("utilisateur").all():
            changements = []

            # Presence
            if p.date_entree:
                jours = max((aujourdhui - p.date_entree).days, 0)
                nouvelle_presence = str(round(jours / 365.25, 2))
                if p.presence != nouvelle_presence:
                    changements.append(f"presence: {p.presence!r} -> {nouvelle_presence!r}")

            # Carriere et retraite
            age_actuel = p.age
            if age_actuel is not None:
                restant = max(0, 60 - age_actuel)
                unite = "an" if restant <= 1 else "ans"
                nouvelle_carriere = f"{restant} {unite}"
                if p.carriere != nouvelle_carriere:
                    changements.append(f"carriere: {p.carriere!r} -> {nouvelle_carriere!r}")
                if age_actuel >= 60 and p.statut == "ACTIF":
                    changements.append("statut: 'ACTIF' -> 'INACTIF'")
            elif p.carriere != "":
                changements.append(f"carriere: {p.carriere!r} -> ''")

            if changements:
                modifies += 1
                self.stdout.write(f"[{p.matricule}] " + " | ".join(changements))
                if not dry_run:
                    p.save()

        prefixe = "[DRY-RUN] " if dry_run else ""
        self.stdout.write(self.style.SUCCESS(f"{prefixe}{modifies} fiche(s) a mettre a jour."))