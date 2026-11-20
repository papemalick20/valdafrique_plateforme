from django.core.management.base import BaseCommand, CommandError

from apps.synchro import moteur
from apps.synchro.models import SyncLog


class Command(BaseCommand):
    help = "Synchronise le personnel permanent depuis la base source de Valdafrique (lecture seule)."

    def add_arguments(self, parser):
        parser.add_argument("--simuler", action="store_true",
                            help="Calcule le résultat sans rien enregistrer.")

    def handle(self, *args, **options):
        journal = moteur.lancer(declencheur=SyncLog.Declencheur.AUTO, simuler=options["simuler"])
        self.stdout.write(
            f"{journal.get_statut_display()} : {journal.nb_lignes} ligne(s) lue(s), "
            f"{journal.nb_crees} créée(s), {journal.nb_modifies} modifiée(s), "
            f"{journal.nb_ignores} ignorée(s) en {journal.duree_secondes} s"
        )
        if journal.message_erreur:
            self.stderr.write(journal.message_erreur)
        if journal.statut == SyncLog.Statut.ECHEC:
            raise CommandError("La synchronisation a échoué.")