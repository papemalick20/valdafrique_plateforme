from django.db.models import Max, Min, Q, Sum

from apps.personnel.models import AgentExterne, PersonnelPermanent, Stagiaire

from apps.accounts.permissions import agents_visibles, stagiaires_visibles

JOURNALIERS, PRESTATAIRES, PERMANENTS, STAGIAIRES = (
    "journaliers", "prestataires", "permanents", "stagiaires",
)

CHOIX = [
    (JOURNALIERS, "Agents journaliers"),
    (PRESTATAIRES, "Journaliers permanents (prestataires)"),
    (PERMANENTS, "Personnel permanent"),
    (STAGIAIRES, "Stagiaires"),
]

# Colonnes de chaque rapport : (en-tête, fonction qui lit la valeur sur une ligne).
# Les valeurs restent « brutes » (dates, nombres) pour servir aussi aux exports Excel et PDF.
COLONNES = {
    JOURNALIERS: [
        ("Nom", lambda l: l.nom),
        ("Prénom", lambda l: l.prenom),
        ("N° pièce", lambda l: l.numero_piece),
        ("Service", lambda l: l.service.nom),
        ("Heures sup.", lambda l: l.heures_sup or 0),
        ("Jours effectués", lambda l: l.jours or 0),
        ("Date début", lambda l: l.premier_debut),
        ("Date fin", lambda l: l.dernier_fin),
    ],
    PRESTATAIRES: [
        ("Nom", lambda l: l.nom),
        ("Prénom", lambda l: l.prenom),
        ("N° pièce", lambda l: l.numero_piece),
        ("Service", lambda l: l.service.nom),
        ("Société", lambda l: l.societe),
        ("Date début", lambda l: l.date_debut),
    ],
    PERMANENTS: [
        ("Nom", lambda l: l.nom),
        ("Prénom", lambda l: l.prenom),
        ("Matricule", lambda l: l.matricule),
        ("Service", lambda l: l.service.nom),
    ],
    STAGIAIRES: [
        ("Nom", lambda l: l.nom),
        ("Prénom", lambda l: l.prenom),
        ("E-mail", lambda l: l.email),
        ("Établissement", lambda l: l.etablissement),
        ("Service", lambda l: l.service.nom),
        ("Durée", lambda l: l.get_duree_mois_display()),
        ("Date début", lambda l: l.date_debut),
        ("Date fin", lambda l: l.date_fin),
    ],
}

NOTES = {
    JOURNALIERS: "Sont listés les agents ayant au moins un contrat qui chevauche la période. "
                 "Les heures supplémentaires et les jours effectués sont cumulés sur ces contrats ; "
                 "les dates sont le premier début et la dernière fin.",
    PRESTATAIRES: "Sont listés les prestataires déjà en poste à la fin de la période "
                  "(leur date de début est antérieure ou égale à la date de fin).",
    PERMANENTS: "Le filtre par période ne s'applique pas au personnel permanent.",
    STAGIAIRES: "Sont listés les stagiaires dont le stage chevauche la période.",
}


def construire(type_rapport, debut=None, fin=None, service=None, statut=None, utilisateur=None):
    """Retourne le queryset du rapport demandé, trié par nom.

    Un responsable de service ne voit que les agents et les stagiaires qu'il a ajoutés,
    et jamais le personnel permanent.
    """
    est_responsable = (
        utilisateur is not None and utilisateur.role == utilisateur.Role.RESPONSABLE
    )

    if type_rapport == JOURNALIERS:
        queryset = AgentExterne.objects.filter(type_agent=AgentExterne.TypeAgent.JOURNALIER)
        if utilisateur is not None:
            queryset = agents_visibles(utilisateur, queryset)
        periode = Q()
        if debut:
            periode &= Q(contrats__date_fin__gte=debut)
        if fin:
            periode &= Q(contrats__date_debut__lte=fin)
        if periode:
            queryset = queryset.filter(periode)
        # filter() avant annotate() : les totaux ne portent que sur les contrats de la période
        queryset = queryset.annotate(
            heures_sup=Sum("contrats__nb_heures_sup"),
            jours=Sum("contrats__nb_jours_effectues"),
            premier_debut=Min("contrats__date_debut"),
            dernier_fin=Max("contrats__date_fin"),
        )
    elif type_rapport == PRESTATAIRES:
        queryset = AgentExterne.objects.filter(type_agent=AgentExterne.TypeAgent.PERMANENT)
        if utilisateur is not None:
            queryset = agents_visibles(utilisateur, queryset)
        if fin:
            queryset = queryset.filter(Q(date_debut__isnull=True) | Q(date_debut__lte=fin))
    elif type_rapport == PERMANENTS:
        queryset = PersonnelPermanent.objects.exclude(utilisateur__en_attente=True)
        if est_responsable:
            queryset = queryset.none()
    else:
        queryset = Stagiaire.objects.all()
        if utilisateur is not None:
            queryset = stagiaires_visibles(utilisateur, queryset)
        if debut:
            queryset = queryset.filter(date_fin__gte=debut)
        if fin:
            queryset = queryset.filter(date_debut__lte=fin)

    if service:
        queryset = queryset.filter(service=service)
    if statut:
        queryset = queryset.filter(statut=statut)
    return queryset.select_related("service").order_by("nom", "prenom", "pk")

def types_autorises(utilisateur):
    """Types de rapports accessibles à l'utilisateur."""
    types = [code for code, _ in CHOIX]
    if utilisateur.role == utilisateur.Role.RESPONSABLE:
        types.remove(PERMANENTS)
        if not utilisateur.acces_agents:
            types = [t for t in types if t not in (JOURNALIERS, PRESTATAIRES)]
    return types