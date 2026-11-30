from django.views.generic import ListView, TemplateView
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views import View
from django.views.generic import ListView, TemplateView

from apps.accounts.permissions import LectureMixin
from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.personnel.mixins import GrilleMixin
from apps.personnel.models import AgentExterne
from apps.accounts.permissions import LectureMixin
from apps.personnel.mixins import GrilleMixin
from apps.personnel.models import AgentExterne

from . import queries, exports
from .forms import RapportForm
from .rapports import CHOIX, COLONNES, JOURNALIERS, NOTES, construire, types_autorises


class TableauDeBordView(LectureMixin, TemplateView):
    template_name = "reporting/tableau_de_bord.html"

    def dispatch(self, request, *args, **kwargs):
        # Le responsable de service a sa propre page d'accueil
        if request.user.is_authenticated and request.user.role == request.user.Role.RESPONSABLE:
            return redirect("personnel:mon_espace")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        kpi = queries.indicateurs()
        contexte["kpi"] = kpi
        contexte["a_renouveler"] = queries.contrats_a_renouveler()
        contexte["graphiques"] = queries.donnees_graphiques(kpi)
        return contexte


class RapportView(GrilleMixin, ListView):
    template_name = "reporting/rapport.html"

    def get_queryset(self):
        autorises = types_autorises(self.request.user)
        donnees = self.request.GET.copy()
        donnees.setdefault("type", autorises[0])
        self.form = RapportForm(donnees, utilisateur=self.request.user)
        self.type_rapport = donnees["type"] if donnees["type"] in autorises else autorises[0]
        if not self.form.is_valid():
            return AgentExterne.objects.none()
        criteres = self.form.cleaned_data
        return construire(
            self.type_rapport,
            debut=criteres["date_debut"], fin=criteres["date_fin"],
            service=criteres["service"], statut=criteres["statut"],
        )

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        colonnes = COLONNES[self.type_rapport]
        contexte.update(
            form=self.form,
            titre_rapport=dict(CHOIX)[self.type_rapport],
            note_periode=NOTES[self.type_rapport],
            en_tetes=[libelle for libelle, _ in colonnes],
            lignes=[[lire(ligne) for _, lire in colonnes] for ligne in contexte["page_obj"]],
        )
        return contexte







# class TableauDeBordView(LectureMixin, TemplateView):
#     template_name = "reporting/tableau_de_bord.html"

#     def get_context_data(self, **kwargs):
#         contexte = super().get_context_data(**kwargs)
#         kpi = queries.indicateurs()
#         contexte["kpi"] = kpi
#         contexte["a_renouveler"] = queries.contrats_a_renouveler()
#         contexte["graphiques"] = queries.donnees_graphiques(kpi)
#         return contexte

#         def dispatch(self, request, *args, **kwargs):
#             if request.user.is_authenticated and request.user.role == request.user.Role.RESPONSABLE:
#                return redirect("personnel:mon_espace")
#             return super().dispatch(request, *args, **kwargs)


# class RapportView(GrilleMixin, ListView):
#     template_name = "reporting/rapport.html"

#     def get_queryset(self):
#         donnees = self.request.GET.copy()
#         donnees.setdefault("type", JOURNALIERS)
#         self.form = RapportForm(donnees, utilisateur=self.request.user)      # RapportView
#         self.type_rapport = donnees["type"] if donnees["type"] in COLONNES else JOURNALIERS

#         if not self.form.is_valid():
#             return AgentExterne.objects.none()
#         criteres = self.form.cleaned_data
#         return construire(
#             self.type_rapport,
#             debut=criteres["date_debut"], fin=criteres["date_fin"],
#             service=criteres["service"], statut=criteres["statut"],
#         )

#     def get_context_data(self, **kwargs):
#         contexte = super().get_context_data(**kwargs)
#         colonnes = COLONNES[self.type_rapport]
#         contexte.update(
#             form=self.form,
#             titre_rapport=dict(CHOIX)[self.type_rapport],
#             note_periode=NOTES[self.type_rapport],
#             en_tetes=[libelle for libelle, _ in colonnes],
#             lignes=[[lire(ligne) for _, lire in colonnes] for ligne in contexte["page_obj"]],
#         )
#         return contexte


class ExportView(LectureMixin, View):
    """Exporte tous les résultats filtrés (sans pagination) en Excel ou en PDF."""

    def get(self, request, format_fichier):
        if format_fichier not in ("excel", "pdf"):
            raise Http404
        
        donnees = request.GET.copy()
        donnees.setdefault("type", types_autorises(request.user)[0])
        form = RapportForm(donnees, utilisateur=request.user)                # ExportView
        if not form.is_valid():
            messages.error(request, "Critères invalides : corrigez-les avant d'exporter.")
            return redirect("reporting:rapport")

        criteres = form.cleaned_data
        type_rapport = criteres["type"]
        resultats = construire(
            type_rapport,
            debut=criteres["date_debut"], fin=criteres["date_fin"],
            service=criteres["service"], statut=criteres["statut"],
        )
        colonnes = COLONNES[type_rapport]
        en_tetes = [libelle for libelle, _ in colonnes]
        lignes = [[lire(ligne) for _, lire in colonnes] for ligne in resultats]

        titre = dict(CHOIX)[type_rapport]
        resume = exports.resume_criteres(criteres)
        auteur = f"{request.user.prenom} {request.user.nom}"

        if format_fichier == "excel":
            contenu = exports.generer_excel(titre, resume, en_tetes, lignes, auteur)
            type_mime, extension = exports.XLSX, "xlsx"
        else:
            contenu = exports.generer_pdf(titre, resume, en_tetes, lignes, auteur)
            type_mime, extension = exports.PDF, "pdf"

        detail = " ; ".join(f"{libelle} : {valeur}" for libelle, valeur in resume)
        enregistrer_action(
            AuditLog.Action.EXPORT, request.user, request=request,
            description=f"Export {extension.upper()} · {titre} · {len(lignes)} ligne(s) · {detail}",
        )

        reponse = HttpResponse(contenu, content_type=type_mime)
        reponse["Content-Disposition"] = (
            f'attachment; filename="{exports.nom_fichier(type_rapport, extension)}"'
        )
        return reponse