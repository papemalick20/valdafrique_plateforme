from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, UpdateView
from django_filters.views import FilterView

from apps.accounts.models import Utilisateur
from apps.accounts.permissions import EcritureMixin, LectureMixin, ecriture_requise
from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.contrats.models import ContratJournalier
from apps.contrats.services import creer_contrat, renouveler

from .filters import AgentExterneFilter, PersonnelPermanentFilter, StagiaireFilter
from .forms import AgentExterneForm, PersonnelPermanentForm, StagiaireForm
from .models import AgentExterne, PersonnelPermanent, Stagiaire, Statut
from .services import renouveler_stage
from .mixins import GrilleMixin


class AgentListeView(LectureMixin, FilterView):
    model = AgentExterne
    filterset_class = AgentExterneFilter
    template_name = "personnel/agent_liste.html"
    paginate_by = 20

    def get_queryset(self):
        return AgentExterne.objects.select_related("service").prefetch_related("contrats")

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        parametres = self.request.GET.copy()
        parametres.pop("page", None)
        contexte["querystring"] = parametres.urlencode()
        return contexte


class AgentDetailView(LectureMixin, DetailView):
    model = AgentExterne
    context_object_name = "agent"
    template_name = "personnel/agent_detail.html"

    def get_queryset(self):
        return AgentExterne.objects.select_related("service").prefetch_related("contrats")

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        agent = self.object
        dernier = agent.dernier_contrat
        contexte["contrats"] = agent.contrats.select_related("cree_par").order_by("-date_debut")
        contexte["peut_renouveler"] = bool(
            dernier
            and not agent.est_prestataire
            and not ContratJournalier.objects.filter(contrat_precedent=dernier).exists()
        )
        return contexte


class AgentCreationView(EcritureMixin, CreateView):
    model = AgentExterne
    form_class = AgentExterneForm
    template_name = "personnel/agent_form.html"

    def form_valid(self, form):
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


class AgentModificationView(EcritureMixin, UpdateView):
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


# ---------- Éléments communs ----------

class AgentListeView(GrilleMixin, FilterView):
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
        return self.ordonner(base)


class PermanentListeView(GrilleMixin, FilterView):
    model = PersonnelPermanent
    filterset_class = PersonnelPermanentFilter
    template_name = "personnel/permanent_liste.html"
    tris = {
        "nom": ("nom", "prenom"),
        "matricule": ("matricule",),
        "fonction": ("fonction", "nom"),
        "service": ("service__nom", "nom"),
        "statut": ("statut", "nom"),
    }

    def get_queryset(self):
        return self.ordonner(PersonnelPermanent.objects.select_related("service", "utilisateur"))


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
        return self.ordonner(Stagiaire.objects.select_related("service", "utilisateur"))


class FormulaireMixin:
    """Formulaire unique (création et modification) : titre, aide et bouton Annuler."""
    template_name = "personnel/formulaire.html"
    titre_creation = ""
    aide = ""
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
    """Active ou désactive une fiche, et le compte qui lui est lié."""
    nouveau = Statut.INACTIF if objet.statut == Statut.ACTIF else Statut.ACTIF
    compte = objet.utilisateur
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


# ---------- Personnel permanent ----------

class PermanentListeView(GrilleMixin, FilterView):
    model = PersonnelPermanent
    filterset_class = PersonnelPermanentFilter
    template_name = "personnel/permanent_liste.html"
    tris = {
        "nom": ("nom", "prenom"),
        "matricule": ("matricule",),
        "fonction": ("fonction", "nom"),
        "service": ("service__nom", "nom"),
        "statut": ("statut", "nom"),
    }

    def get_queryset(self):
        return self.ordonner(PersonnelPermanent.objects.select_related("service", "utilisateur"))


class PermanentDetailView(LectureMixin, DetailView):
    model = PersonnelPermanent
    context_object_name = "personne"
    template_name = "personnel/permanent_detail.html"

    def get_queryset(self):
        return PersonnelPermanent.objects.select_related("service", "utilisateur")


class PermanentCreationView(EcritureMixin, FormulaireMixin, CreateView):
    model = PersonnelPermanent
    form_class = PersonnelPermanentForm
    titre_creation = "Nouveau personnel permanent"
    aide = ("Le compte de connexion se crée dans l'administration avec le même matricule : "
            "il est alors relié automatiquement à cette fiche.")
    nom_liste, nom_detail = "permanent_liste", "permanent_detail"
    action = AuditLog.Action.CREATION
    message = "La fiche a été créée."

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


@ecriture_requise
@require_POST
def permanent_changer_statut(request, pk):
    return _basculer_statut(request, get_object_or_404(PersonnelPermanent, pk=pk), "permanent_detail")


# ---------- Stagiaires ----------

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
        return self.ordonner(Stagiaire.objects.select_related("service", "utilisateur"))


class StagiaireDetailView(LectureMixin, DetailView):
    model = Stagiaire
    context_object_name = "stagiaire"
    template_name = "personnel/stagiaire_detail.html"

    def get_queryset(self):
        return Stagiaire.objects.select_related("service", "utilisateur")

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["renouvellements"] = self.object.renouvellements.select_related("valide_par")
        contexte["durees"] = Stagiaire.Duree.choices
        return contexte


class StagiaireCreationView(EcritureMixin, FormulaireMixin, CreateView):
    model = Stagiaire
    form_class = StagiaireForm
    titre_creation = "Nouveau stagiaire"
    aide = ("La date de fin est calculée automatiquement (début + durée). "
            "Le stagiaire pourra créer son compte avec cette même adresse e-mail.")
    lignes = 4
    nom_liste, nom_detail = "stagiaire_liste", "stagiaire_detail"
    action = AuditLog.Action.CREATION
    message = "La fiche a été créée."


class StagiaireModificationView(EcritureMixin, FormulaireMixin, UpdateView):
    model = Stagiaire
    form_class = StagiaireForm
    lignes = 4
    nom_liste, nom_detail = "stagiaire_liste", "stagiaire_detail"


@ecriture_requise
@require_POST
def stagiaire_changer_statut(request, pk):
    return _basculer_statut(request, get_object_or_404(Stagiaire, pk=pk), "stagiaire_detail")


@ecriture_requise
@require_POST
def stagiaire_renouveler(request, pk):
    stagiaire = get_object_or_404(Stagiaire, pk=pk)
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