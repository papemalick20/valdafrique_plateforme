from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q


class LectureMixin(LoginRequiredMixin):
    """Tout utilisateur connecté (Administrateur, Agent RH, Responsable, Consultation)."""


class EcritureMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Administrateur et Agent RH : création et modification."""

    def test_func(self):
        return self.request.user.peut_modifier


class PersonnelPermanentAccesMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Liste et fiches du personnel permanent : fermées aux responsables de service."""

    def test_func(self):
        return self.request.user.role != self.request.user.Role.RESPONSABLE

class AgentsAccesMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Journaliers, prestataires et contrats : fermés aux responsables dont aucun service
    n'accueille de journaliers."""

    def test_func(self):
        return self.request.user.acces_agents


def ecriture_requise(vue):
    """Même règle pour une vue-fonction."""
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.peut_modifier:
            raise PermissionDenied
        return vue(request, *args, **kwargs)
    return login_required(enveloppe)


def services_geres(utilisateur):
    """Services dont l'utilisateur est le responsable (avec leurs sous-services)."""
    from apps.organisation.models import Service

    fiche = getattr(utilisateur, "fiche_personnel", None)
    if fiche is None:
        return Service.objects.none()
    return Service.objects.filter(Q(responsable=fiche) | Q(parent__responsable=fiche))


def services_stagiaires(utilisateur):
    """Services pour lesquels l'utilisateur peut gérer des stagiaires."""
    from apps.organisation.models import Service

    if utilisateur.peut_modifier:
        return Service.objects.filter(actif=True)
    return services_geres(utilisateur).filter(actif=True)


def services_agents(utilisateur):
    """Services où l'utilisateur peut gérer des journaliers et des prestataires."""
    from apps.organisation.models import Service

    base = Service.objects.filter(actif=True, accepte_journaliers=True)
    if utilisateur.peut_modifier:
        return base
    return services_geres(utilisateur).filter(actif=True, accepte_journaliers=True)


def peut_saisir_pointage(utilisateur, contrat):
    """Administrateur et Agent RH, ou responsable qui a ajouté l'agent."""
    if utilisateur.peut_modifier:
        return True
    return (
        contrat.agent.cree_par_id == utilisateur.pk
        and services_geres(utilisateur).filter(pk=contrat.agent.service_id).exists()
    )


def peut_gerer_stagiaire(utilisateur, stagiaire):
    """Administrateur et Agent RH, ou responsable qui a ajouté le stagiaire."""
    if not services_stagiaires(utilisateur).filter(pk=stagiaire.service_id).exists():
        return False
    return utilisateur.peut_modifier or stagiaire.cree_par_id == utilisateur.pk


def peut_gerer_agent(utilisateur, agent):
    """Administrateur et Agent RH, ou responsable qui a ajouté l'agent."""
    if not services_agents(utilisateur).filter(pk=agent.service_id).exists():
        return False
    return utilisateur.peut_modifier or agent.cree_par_id == utilisateur.pk


def stagiaires_visibles(utilisateur, queryset):
    """Un responsable de service ne voit que les stagiaires qu'il a lui-même ajoutés."""
    if utilisateur.role == utilisateur.Role.RESPONSABLE:
        return queryset.filter(cree_par=utilisateur)
    return queryset


def agents_visibles(utilisateur, queryset):
    """Un responsable ne voit que les journaliers et prestataires qu'il a ajoutés."""
    if utilisateur.role == utilisateur.Role.RESPONSABLE:
        return queryset.filter(cree_par=utilisateur)
    return queryset


def contrats_visibles(utilisateur, queryset):
    """Un responsable ne voit que les contrats des agents qu'il a ajoutés."""
    if utilisateur.role == utilisateur.Role.RESPONSABLE:
        return queryset.filter(agent__cree_par=utilisateur)
    return queryset

class AdministrateurMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Réservé à l'Administrateur."""

    def test_func(self):
        return self.request.user.est_administrateur

def peut_reinitialiser(acteur, cible):
    """L'Administrateur réinitialise tous les comptes ; le RH, seulement Consultation et Responsable."""
    if acteur.est_administrateur:
        return True
    if acteur.role == acteur.Role.AGENT_RH:
        return cible.role in (acteur.Role.CONSULTATION, acteur.Role.RESPONSABLE)
    return False