import time

from django.conf import settings
from django.db import connections, transaction

from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action

from . import configuration
from .importeurs import importer_permanents
from .models import SyncLog


class ErreurSynchro(Exception):
    pass


def source_configuree():
    return "source" in settings.DATABASES


def lire_source(sql, parametres=None):
    """Exécute un SELECT en lecture seule sur la base source et retourne une liste de dictionnaires."""
    if not sql.lstrip().lower().startswith("select"):
        raise ErreurSynchro("Seules les requêtes SELECT sont autorisées sur la base source.")
    with transaction.atomic(using="source"):
        with connections["source"].cursor() as curseur:
            curseur.execute("SET TRANSACTION READ ONLY")
            curseur.execute(sql, parametres or [])
            colonnes = [colonne[0] for colonne in curseur.description]
            return [dict(zip(colonnes, ligne)) for ligne in curseur.fetchall()]


def lancer(declencheur=SyncLog.Declencheur.AUTO, utilisateur=None, simuler=False):
    """Lance une synchronisation (ou une simulation sans rien enregistrer) et retourne son journal."""
    nom = "Personnel permanent" + (" (simulation)" if simuler else "")
    journal = SyncLog(source=nom, declencheur=declencheur, utilisateur=utilisateur,
                      statut=SyncLog.Statut.ECHEC)
    debut = time.monotonic()
    try:
        if not source_configuree():
            raise ErreurSynchro(
                "La base source n'est pas configurée : renseignez les variables SOURCE_DB_* du fichier .env."
            )
        lignes = lire_source(configuration.REQUETE_PERSONNEL_PERMANENT)
        with transaction.atomic():
            resultat = importer_permanents(lignes)
            if simuler:
                transaction.set_rollback(True)     # on annule tout : simple aperçu
        journal.nb_lignes = len(lignes)
        journal.nb_crees = resultat["crees"]
        journal.nb_modifies = resultat["modifies"]
        journal.nb_ignores = resultat["ignores"]
        journal.statut = SyncLog.Statut.PARTIEL if resultat["erreurs"] else SyncLog.Statut.SUCCES
        journal.message_erreur = "\n".join(resultat["erreurs"][:100])
    except Exception as erreur:
        journal.message_erreur = str(erreur)

    journal.duree_secondes = round(time.monotonic() - debut, 2)
    journal.save()
    enregistrer_action(
        AuditLog.Action.SYNCHRO, utilisateur,
        description=(f"{nom} : {journal.get_statut_display()}, {journal.nb_crees} créée(s), "
                     f"{journal.nb_modifies} modifiée(s), {journal.nb_ignores} ignorée(s)"),
    )
    return journal