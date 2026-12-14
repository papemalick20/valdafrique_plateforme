from datetime import timedelta
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, TemplateView, UpdateView
from django_filters.views import FilterView
from django.db.models import Count
from django.views.generic import ListView
from django.urls import reverse_lazy
from .forms import ReligionForm
from apps.accounts.models import Utilisateur
from apps.accounts.permissions import (
    AgentsAccesMixin, EcritureMixin, LectureMixin, PersonnelPermanentAccesMixin,
    agents_visibles, ecriture_requise, peut_gerer_agent, peut_gerer_stagiaire,
    services_agents, services_geres, services_stagiaires, stagiaires_visibles,
)
from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.contrats.models import ContratJournalier
from apps.contrats.services import creer_contrat, renouveler

from .filters import AgentExterneFilter, PersonnelPermanentFilter, StagiaireFilter
from .forms import AgentExterneForm, PersonnelPermanentForm, StagiaireForm
from .mixins import (
    AgentFormMixin, AgentGestionMixin, GrilleMixin, StagiaireFormMixin, StagiaireGestionMixin,
)
from .models import AgentExterne, PersonnelPermanent, Stagiaire, Statut, Religion
from .services import renouveler_stage


# =====================================================================
# Éléments communs
# =====================================================================

class FormulaireMixin:
    """Formulaire unique (création et modification) : titre, aide et bouton Annuler."""
    template_name = "personnel/formulaire.html"
    titre_creation = ""
    aide = ""
    section = ""
    lignes = 3
    nom_liste = ""
    nom_detail = ""
    action = AuditLog.Action.MODIFICATION
    message = "Les modifications ont été enregistrées."

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        modification = bool(getattr(self.object, "pk", None))
        contexte.update(
            titre=f"Modifier {self.object.nom_complet}" if modification else self.titre_creation,
            aide="" if modification else self.aide,
            lignes=self.lignes,
            section=self.section,
            url_liste=reverse(f"personnel:{self.nom_liste}"),
            url_retour=(
                reverse(f"personnel:{self.nom_detail}", args=[self.object.pk])
                if modification else reverse(f"personnel:{self.nom_liste}")
            ),
        )
        return contexte

    def form_valid(self, form):
        reponse = super().form_valid(form)
        enregistrer_action(self.action, self.request.user, self.object, request=self.request)
        messages.success(self.request, self.message)
        return reponse

    def get_success_url(self):
        return reverse(f"personnel:{self.nom_detail}", args=[self.object.pk])


def _basculer_statut(request, objet, nom_detail):
    """Active ou désactive une fiche, et le compte qui lui est lié (s'il y en a un)."""
    nouveau = Statut.INACTIF if objet.statut == Statut.ACTIF else Statut.ACTIF
    compte = getattr(objet, "utilisateur", None)       # un stagiaire n'a pas de compte
    if compte and compte == request.user and nouveau == Statut.INACTIF:
        messages.error(request, "Vous ne pouvez pas désactiver votre propre fiche.")
        return redirect(f"personnel:{nom_detail}", pk=objet.pk)

    objet.statut = nouveau
    objet.save()
    if compte:
        compte.is_active = nouveau == Statut.ACTIF
        compte.save(update_fields=["is_active"])

    if nouveau == Statut.ACTIF:
        action, texte = AuditLog.Action.MODIFICATION, "réactivée"
    else:
        action, texte = AuditLog.Action.DESACTIVATION, "désactivée"
    enregistrer_action(action, request.user, objet, request=request)
    messages.success(request, f"{objet.nom_complet} : fiche {texte}.")
    return redirect(f"personnel:{nom_detail}", pk=objet.pk)


# =====================================================================
# Journaliers et prestataires
# =====================================================================

class AgentListeView(AgentsAccesMixin, GrilleMixin, FilterView):
    model = AgentExterne
    filterset_class = AgentExterneFilter
    template_name = "personnel/agent_liste.html"
    tris = {
        "nom": ("nom", "prenom"),
        "piece": ("numero_piece",),
        "type": ("type_agent", "nom"),
        "service": ("service__nom", "nom"),
        "statut": ("statut", "nom"),
    }

    def get_queryset(self):
        base = AgentExterne.objects.select_related("service").prefetch_related("contrats")
        return self.ordonner(agents_visibles(self.request.user, base))

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["peut_ajouter"] = services_agents(self.request.user).exists()
        return contexte


class AgentDetailView(AgentsAccesMixin, DetailView):
    model = AgentExterne
    context_object_name = "agent"
    template_name = "personnel/agent_detail.html"

    def get_queryset(self):
        base = AgentExterne.objects.select_related("service").prefetch_related("contrats")
        return agents_visibles(self.request.user, base)

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        agent = self.object
        utilisateur = self.request.user
        dernier = agent.dernier_contrat
        contexte["contrats"] = agent.contrats.select_related("cree_par").order_by("-date_debut")
        contexte["peut_renouveler"] = bool(
            dernier
            and not agent.est_prestataire
            and not ContratJournalier.objects.filter(contrat_precedent=dernier).exists()
        )
        contexte["peut_gerer"] = peut_gerer_agent(utilisateur, agent)
        contexte["peut_saisir"] = utilisateur.peut_modifier or (
            agent.cree_par_id == utilisateur.pk
            and services_geres(utilisateur).filter(pk=agent.service_id).exists()
        )
        return contexte


class AgentCreationView(AgentGestionMixin, AgentFormMixin, CreateView):
    model = AgentExterne
    form_class = AgentExterneForm
    template_name = "personnel/agent_form.html"

    def form_valid(self, form):
        form.instance.cree_par = self.request.user
        try:
            with transaction.atomic():   # tout est enregistré, ou rien
                agent = form.save()
                if agent.type_agent == AgentExterne.TypeAgent.JOURNALIER:
                    creer_contrat(agent, form.cleaned_data["date_debut"], self.request.user)
        except ValidationError as erreur:
            form.add_error(None, erreur)
            return self.form_invalid(form)

        self.object = agent
        enregistrer_action(AuditLog.Action.CREATION, self.request.user, agent, request=self.request)
        messages.success(self.request, f"{agent.nom_complet} a été enregistré.")
        return redirect("personnel:agent_detail", pk=agent.pk)


class AgentModificationView(AgentGestionMixin, AgentFormMixin, UpdateView):
    model = AgentExterne
    form_class = AgentExterneForm
    template_name = "personnel/agent_form.html"

    def form_valid(self, form):
        reponse = super().form_valid(form)
        enregistrer_action(AuditLog.Action.MODIFICATION, self.request.user, self.object, request=self.request)
        messages.success(self.request, "Les modifications ont été enregistrées.")
        return reponse

    def get_success_url(self):
        return reverse("personnel:agent_detail", args=[self.object.pk])


@ecriture_requise
@require_POST
def agent_renouveler(request, pk):
    agent = get_object_or_404(AgentExterne, pk=pk)
    contrat = agent.dernier_contrat
    motif = request.POST.get("motif", "").strip()
    try:
        if agent.est_prestataire or contrat is None:
            raise ValidationError("Cet agent n'a aucun contrat à renouveler.")
        if not motif:
            raise ValidationError("Le motif du renouvellement est obligatoire.")
        nouveau = renouveler(contrat, motif, request.user)
    except ValidationError as erreur:
        messages.error(request, " ".join(erreur.messages))
    else:
        enregistrer_action(AuditLog.Action.RENOUVELLEMENT, request.user, nouveau, request=request)
        messages.success(request, f"Contrat renouvelé jusqu'au {nouveau.date_fin:%d/%m/%Y}.")
    return redirect("personnel:agent_detail", pk=agent.pk)


@ecriture_requise
@require_POST
def agent_promouvoir(request, pk):
    agent = get_object_or_404(AgentExterne, pk=pk)
    if agent.est_prestataire:
        messages.info(request, "Cet agent est déjà prestataire.")
    else:
        agent.promouvoir()
        enregistrer_action(AuditLog.Action.PROMOTION, request.user, agent, request=request)
        messages.success(request, f"{agent.nom_complet} est maintenant journalier permanent (prestataire).")
    return redirect("personnel:agent_detail", pk=agent.pk)


@ecriture_requise
@require_POST
def agent_changer_statut(request, pk):
    agent = get_object_or_404(AgentExterne, pk=pk)
    if agent.statut == Statut.ACTIF:
        agent.statut = Statut.INACTIF
        action, texte = AuditLog.Action.DESACTIVATION, "désactivé"
    else:
        agent.statut = Statut.ACTIF
        action, texte = AuditLog.Action.MODIFICATION, "réactivé"
    agent.save()
    enregistrer_action(action, request.user, agent, request=request)
    messages.success(request, f"{agent.nom_complet} a été {texte}.")
    return redirect("personnel:agent_detail", pk=agent.pk)


# =====================================================================
# Personnel permanent (Administrateur, Agent RH et Consultation ; jamais les responsables)
# =====================================================================

class PermanentListeView(PersonnelPermanentAccesMixin, GrilleMixin, FilterView):
    model = PersonnelPermanent
    filterset_class = PersonnelPermanentFilter
    template_name = "personnel/permanent_liste.html"
    tris = {
        "nom": ("nom", "prenom"),
        "matricule": ("matricule",),
        "sexe": ("sexe", "nom"),
        "date_naissance": ("date_naissance", "nom"),
        "lieu_naissance": ("lieu_naissance", "nom"),
        "situation_familiale": ("situation_familiale", "nom"),
        "nombre_enfants": ("nombre_enfants", "nom"),
        "religion": ("religion__nom", "nom"),
        "fonction": ("fonction", "nom"),
        "service": ("service__nom", "nom"),
        "grade": ("grade", "nom"),
        "niveau": ("niveau", "nom"),
        "type_remuneration": ("type_remuneration", "nom"),
        "date_entree": ("date_entree", "nom"),
        "date_fin_exoneration": ("date_fin_exoneration", "nom"),
        "presence": ("presence", "nom"),
        "statut": ("statut", "nom"),
    }

    def get_queryset(self):
        base = PersonnelPermanent.objects.select_related("service", "utilisateur", "religion")
        return self.ordonner(base.exclude(utilisateur__en_attente=True))

class PermanentDetailView(PersonnelPermanentAccesMixin, DetailView):
    model = PersonnelPermanent
    context_object_name = "personne"
    template_name = "personnel/permanent_detail.html"

    def get_queryset(self):
        return PersonnelPermanent.objects.select_related("service", "utilisateur")


class PermanentCreationView(EcritureMixin, FormulaireMixin, CreateView):
    model = PersonnelPermanent
    form_class = PersonnelPermanentForm
    titre_creation = "Nouveau personnel permanent"
    aide = ("Cette fiche fait partie de l'effectif. Renseignez l'adresse e-mail seulement si la personne doit "
            "avoir un compte : elle créera alors son compte avec cette adresse, et son matricule lui sera "
            "envoyé à la validation.")
    nom_liste, nom_detail = "permanent_liste", "permanent_detail"
    action = AuditLog.Action.CREATION
    message = "La fiche a été créée."
    section = "Personnel permanent"
    template_name = "personnel/permanent_form.html"
    section = "Personnel permanent"

    def form_valid(self, form):
        reponse = super().form_valid(form)
        compte = Utilisateur.objects.filter(
            matricule=self.object.matricule, fiche_personnel__isnull=True
        ).first()
        if compte:
            self.object.utilisateur = compte
            self.object.save(update_fields=["utilisateur"])
        return reponse


class PermanentModificationView(EcritureMixin, FormulaireMixin, UpdateView):
    model = PersonnelPermanent
    form_class = PersonnelPermanentForm
    nom_liste, nom_detail = "permanent_liste", "permanent_detail"
    section = "Personnel permanent"
    template_name = "personnel/permanent_form.html"
    section = "Personnel permanent"


@ecriture_requise
@require_POST
def permanent_changer_statut(request, pk):
    return _basculer_statut(request, get_object_or_404(PersonnelPermanent, pk=pk), "permanent_detail")


# =====================================================================
# Stagiaires (ajoutés et gérés par le responsable du service concerné)
# =====================================================================

class StagiaireListeView(GrilleMixin, FilterView):
    model = Stagiaire
    filterset_class = StagiaireFilter
    template_name = "personnel/stagiaire_liste.html"
    tris = {
        "nom": ("nom", "prenom"),
        "etablissement": ("etablissement", "nom"),
        "service": ("service__nom", "nom"),
        "duree": ("duree_mois", "nom"),
        "debut": ("date_debut", "nom"),
        "statut": ("statut", "nom"),
    }

    def get_queryset(self):
        base = Stagiaire.objects.select_related("service")
        return self.ordonner(stagiaires_visibles(self.request.user, base))

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["peut_ajouter"] = services_stagiaires(self.request.user).exists()
        return contexte


class StagiaireDetailView(LectureMixin, DetailView):
    model = Stagiaire
    context_object_name = "stagiaire"
    template_name = "personnel/stagiaire_detail.html"

    def get_queryset(self):
        base = Stagiaire.objects.select_related("service")
        return stagiaires_visibles(self.request.user, base)

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["renouvellements"] = self.object.renouvellements.select_related("valide_par")
        contexte["durees"] = Stagiaire.Duree.choices
        contexte["peut_gerer"] = peut_gerer_stagiaire(self.request.user, self.object)
        return contexte


class StagiaireCreationView(StagiaireGestionMixin, StagiaireFormMixin, FormulaireMixin, CreateView):
    model = Stagiaire
    form_class = StagiaireForm
    titre_creation = "Nouveau stagiaire"
    aide = "La date de fin est calculée automatiquement (début + durée)."
    lignes = 4
    nom_liste, nom_detail = "stagiaire_liste", "stagiaire_detail"
    action = AuditLog.Action.CREATION
    message = "Le stagiaire a été enregistré."
    section = "Stagiaires"

    def form_valid(self, form):
        form.instance.cree_par = self.request.user
        return super().form_valid(form)


class StagiaireModificationView(StagiaireGestionMixin, StagiaireFormMixin, FormulaireMixin, UpdateView):
    model = Stagiaire
    form_class = StagiaireForm
    lignes = 4
    nom_liste, nom_detail = "stagiaire_liste", "stagiaire_detail"
    section = "Stagiaires"


@login_required
@require_POST
def stagiaire_changer_statut(request, pk):
    stagiaire = get_object_or_404(Stagiaire, pk=pk)
    if not peut_gerer_stagiaire(request.user, stagiaire):
        raise PermissionDenied
    return _basculer_statut(request, stagiaire, "stagiaire_detail")


@login_required
@require_POST
def stagiaire_renouveler(request, pk):
    stagiaire = get_object_or_404(Stagiaire, pk=pk)
    if not peut_gerer_stagiaire(request.user, stagiaire):
        raise PermissionDenied
    try:
        duree = int(request.POST.get("duree_mois", ""))
        renouveler_stage(stagiaire, duree, request.user, request.POST.get("motif", "").strip())
    except (ValueError, ValidationError) as erreur:
        texte = " ".join(erreur.messages) if isinstance(erreur, ValidationError) else "Choisissez une durée."
        messages.error(request, texte)
    else:
        enregistrer_action(AuditLog.Action.RENOUVELLEMENT, request.user, stagiaire, request=request)
        messages.success(request, f"Stage prolongé jusqu'au {stagiaire.date_fin:%d/%m/%Y}.")
    return redirect("personnel:stagiaire_detail", pk=stagiaire.pk)


# =====================================================================
# Page d'accueil du responsable de service
# =====================================================================

class MonEspaceView(LectureMixin, TemplateView):
    template_name = "personnel/mon_espace.html"

    def dispatch(self, request, *args, **kwargs):
        # Cette page est réservée aux responsables de service
        if request.user.is_authenticated and request.user.role != request.user.Role.RESPONSABLE:
            return redirect("reporting:tableau_de_bord")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        utilisateur = self.request.user
        jour = timezone.localdate()
        stagiaires = (
            Stagiaire.objects.filter(cree_par=utilisateur)
            .select_related("service").order_by("-date_debut")
        )
        actifs = stagiaires.filter(statut=Statut.ACTIF)
        contexte.update(
            services=services_geres(utilisateur).order_by("nom"),
            stagiaires=stagiaires,
            nb_total=stagiaires.count(),
            nb_en_cours=actifs.filter(date_debut__lte=jour, date_fin__gte=jour).count(),
            nb_bientot=actifs.filter(
                date_fin__gte=jour, date_fin__lte=jour + timedelta(days=30)
            ).count(),
        )
        return contexte

# =====================================================================
# Religions (Administrateur et Agent RH)
# =====================================================================

class ReligionListeView(EcritureMixin, ListView):
    model = Religion
    template_name = "personnel/religion_liste.html"
    context_object_name = "religions"

    def get_queryset(self):
        return Religion.objects.annotate(effectif=Count("personnels")).order_by("nom")

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["sans_religion"] = PersonnelPermanent.objects.filter(religion__isnull=True).count()
        return contexte


class ReligionCreationView(EcritureMixin, CreateView):
    model = Religion
    form_class = ReligionForm
    template_name = "personnel/religion_form.html"
    success_url = reverse_lazy("personnel:religion_liste")

    def form_valid(self, form):
        reponse = super().form_valid(form)
        enregistrer_action(AuditLog.Action.CREATION, self.request.user, self.object, request=self.request)
        messages.success(self.request, f"La religion « {self.object.nom} » a été ajoutée.")
        return reponse


class ReligionModificationView(EcritureMixin, UpdateView):
    model = Religion
    form_class = ReligionForm
    template_name = "personnel/religion_form.html"
    success_url = reverse_lazy("personnel:religion_liste")

    def form_valid(self, form):
        reponse = super().form_valid(form)
        enregistrer_action(AuditLog.Action.MODIFICATION, self.request.user, self.object, request=self.request)
        messages.success(self.request, "La religion a été modifiée.")
        return reponse


@ecriture_requise
@require_POST
def religion_changer_actif(request, pk):
    religion = get_object_or_404(Religion, pk=pk)
    religion.actif = not religion.actif
    religion.save()
    etat = "activée" if religion.actif else "désactivée"
    enregistrer_action(
        AuditLog.Action.MODIFICATION, request.user, religion, request=request,
        description=f"Religion « {religion.nom} » {etat}",
    )
    messages.success(request, f"La religion « {religion.nom} » est {etat}.")
    return redirect("personnel:religion_liste")