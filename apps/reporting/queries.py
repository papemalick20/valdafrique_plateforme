from django.db.models import Count, Sum
from django.utils import timezone

from apps.contrats.models import ContratJournalier
from apps.personnel.models import AgentExterne, PersonnelPermanent, Stagiaire, Statut


def contrats_a_renouveler(jour=None, jours=1):
    """Contrats actifs qui se terminent aujourd'hui ou dans les `jours` prochains jours
    et qui n'ont pas encore été renouvelés."""
    return (
        ContratJournalier.objects.expirent_bientot(jours=jours, jour=jour)
        .filter(agent__statut=Statut.ACTIF, renouvellement__isnull=True)
        .select_related("agent__service")
        .order_by("date_fin")
    )


def indicateurs(jour=None):
    jour = jour or timezone.localdate()
    externes = AgentExterne.objects.filter(statut=Statut.ACTIF)

    permanents = PersonnelPermanent.objects.filter(statut=Statut.ACTIF).count()
    journaliers = externes.filter(type_agent=AgentExterne.TypeAgent.JOURNALIER).count()
    prestataires = externes.filter(type_agent=AgentExterne.TypeAgent.PERMANENT).count()
    stagiaires = Stagiaire.objects.filter(statut=Statut.ACTIF).count()

    journaliers_en_cours = (
        ContratJournalier.objects.en_cours(jour)
        .filter(agent__statut=Statut.ACTIF)
        .values("agent").distinct().count()
    )
    heures = ContratJournalier.objects.filter(
        date_debut__year=jour.year, date_debut__month=jour.month
    ).aggregate(total=Sum("nb_heures_sup"))["total"] or 0

    return {
        "permanents": permanents,
        "journaliers": journaliers,
        "prestataires": prestataires,
        "stagiaires": stagiaires,
        "effectif_total": permanents + journaliers + prestataires + stagiaires,
        "journaliers_en_cours": journaliers_en_cours,
        "expirent_bientot": contrats_a_renouveler(jour).count(),
        "heures_sup_mois": heures,
    }


def effectif_par_service():
    """Effectif actif par service, tous types de personnel confondus."""
    total = {}
    for modele in (PersonnelPermanent, AgentExterne, Stagiaire):
        lignes = (
            modele.objects.filter(statut=Statut.ACTIF)
            .values("service__nom").annotate(n=Count("id"))
        )
        for ligne in lignes:
            total[ligne["service__nom"]] = total.get(ligne["service__nom"], 0) + ligne["n"]
    return sorted(total.items(), key=lambda element: (-element[1], element[0]))


def donnees_graphiques(kpi):
    par_service = effectif_par_service()
    return {
        "types": {
            "labels": ["Permanents", "Journaliers", "Prestataires", "Stagiaires"],
            "valeurs": [kpi["permanents"], kpi["journaliers"], kpi["prestataires"], kpi["stagiaires"]],
        },
        "services": {
            "labels": [nom for nom, _ in par_service],
            "valeurs": [nombre for _, nombre in par_service],
        },
    }