from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand

from apps.accounts.models import Utilisateur
from apps.contrats.services import a_renouveler_pour, jours_alerte


class Command(BaseCommand):
    help = "Envoie par e-mail la liste des contrats journaliers à renouveler, selon les droits de chacun."

    def add_arguments(self, parser):
        parser.add_argument("--simuler", action="store_true",
                            help="Affiche les envois prévus sans rien envoyer.")
        parser.add_argument("--jours", type=int, default=None,
                            help="Délai d'alerte en jours (par défaut : réglage de la plateforme).")

    def handle(self, *args, **options):
        jours = options["jours"] if options["jours"] is not None else jours_alerte()
        Role = Utilisateur.Role
        destinataires = Utilisateur.objects.filter(
            is_active=True, en_attente=False,
            role__in=[Role.ADMINISTRATEUR, Role.AGENT_RH, Role.RESPONSABLE],
        ).order_by("pk")

        envoyes = echecs = 0
        for utilisateur in destinataires:
            contrats = list(a_renouveler_pour(utilisateur, jours))
            if not contrats:
                continue
            lignes = "\n".join(
                f"- {c.agent.nom} {c.agent.prenom} ({c.agent.service}) : fin le {c.date_fin:%d/%m/%Y}"
                for c in contrats
            )
            corps = (
                f"Bonjour {utilisateur.prenom},\n\n"
                f"{len(contrats)} contrat(s) journalier(s) se terminent aujourd'hui ou dans "
                f"{jours} jour(s) et n'ont pas encore été renouvelés :\n\n{lignes}\n\n"
                "Le renouvellement est effectué par le service RH.\n"
                f"{settings.SITE_URL}/contrats/?situation=bientot\n"
            )
            if options["simuler"]:
                self.stdout.write(f"[simulation] {utilisateur.email} : {len(contrats)} contrat(s)")
                continue
            try:
                send_mail(
                    subject=f"Contrats journaliers à renouveler ({len(contrats)})",
                    message=corps, from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[utilisateur.email], fail_silently=False,
                )
                envoyes += 1
            except Exception as erreur:
                echecs += 1
                self.stderr.write(f"Échec d'envoi à {utilisateur.email} : {erreur}")

        if not options["simuler"]:
            self.stdout.write(self.style.SUCCESS(f"{envoyes} e-mail(s) envoyé(s), {echecs} échec(s)."))