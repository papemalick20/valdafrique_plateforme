from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.personnel import effectif


class Command(BaseCommand):
    help = "Importe l'effectif du personnel permanent depuis un fichier Excel (.xls ou .xlsx)."

    def add_arguments(self, parser):
        parser.add_argument("fichier")
        parser.add_argument("--onglet", default="Personnel")
        parser.add_argument("--departements", action="store_true",
                            help="Affiche les départements du fichier et ceux qui ne sont pas reconnus.")
        parser.add_argument("--simuler", action="store_true", help="Calcule le résultat sans rien enregistrer.")
        parser.add_argument("--service-defaut", default=None,
                            help="Code du service attribué aux nouvelles fiches dont le département est inconnu.")

    def handle(self, *args, **options):
        try:
            donnees = effectif.donnees_depuis_lignes(effectif.lire_fichier(options["fichier"], options["onglet"]))
        except (OSError, ValueError) as erreur:
            raise CommandError(str(erreur))
        self.stdout.write(f"{len(donnees)} ligne(s) lue(s).")

        if options["departements"]:
            for nom, effectif_dpt, reconnu in effectif.departements(donnees):
                self.stdout.write(f"  {'OK ' if reconnu else 'ÀCORRIGER'}  {nom} ({effectif_dpt})")
            return

        with transaction.atomic():
            resultat = effectif.importer(donnees, service_defaut=options["service_defaut"])
            if options["simuler"]:
                transaction.set_rollback(True)

        etiquette = "Simulation" if options["simuler"] else "Import terminé"
        self.stdout.write(self.style.SUCCESS(
            f"{etiquette} : {resultat['crees']} créée(s), {resultat['modifies']} modifiée(s), "
            f"{resultat['ignores']} ignorée(s)."
        ))
        for departement, n in resultat["departements_inconnus"].items():
            self.stdout.write(f"  Département inconnu : « {departement} » ({n} ligne(s))")
        for message in resultat["erreurs"][:60]:
            self.stderr.write(message)