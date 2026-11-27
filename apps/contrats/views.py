from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_filters.views import FilterView
from apps.accounts.permissions import (
    AgentsAccesMixin, contrats_visibles, peut_saisir_pointage, services_geres,
)
from apps.audit.models import AuditLog
from apps.audit.services import enregistrer_action
from apps.personnel.mixins import GrilleMixin

from .filters import ContratFilter
from .forms import PointageForm
from .models import ContratJournalier


class ContratListeView(AgentsAccesMixin, GrilleMixin, FilterView):
    model = ContratJournalier
    filterset_class = ContratFilter
    template_name = "contrats/liste.html"
    tris = {
        "agent": ("agent__nom", "agent__prenom"),
        "service": ("agent__service__nom", "agent__nom"),
        "debut": ("date_debut",),
        "fin": ("date_fin",),
        "jours": ("nb_jours_effectues",),
        "heures": ("nb_heures_sup",),
    }
    tri_par_defaut = ("-date_debut", "agent__nom")

    def get_queryset(self):
        base = ContratJournalier.objects.select_related("agent__service")
        return self.ordonner(contrats_visibles(self.request.user, base))

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["ids_services"] = list(
            services_geres(self.request.user).values_list("pk", flat=True)
        )
        return contexte


@login_required
@require_POST
def contrat_pointage(request, pk):
    contrat = get_object_or_404(ContratJournalier.objects.select_related("agent"), pk=pk)
    if not peut_saisir_pointage(request.user, contrat):
        raise PermissionDenied

    form = PointageForm(request.POST, instance=contrat)
    if form.is_valid():
        form.save()
        enregistrer_action(
            AuditLog.Action.MODIFICATION, request.user, contrat, request=request,
            description=(f"Saisie : {contrat.nb_jours_effectues} jour(s), "
                         f"{contrat.nb_heures_sup} h sup. · {contrat}"),
        )
        messages.success(request, "Jours effectués et heures supplémentaires enregistrés.")
    else:
        messages.error(request, " ".join(e for erreurs in form.errors.values() for e in erreurs))

    # Retour à la page d'où vient la saisie (liste filtrée ou fiche de l'agent)
    suite = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(suite, allowed_hosts={request.get_host()}):
        suite = reverse("personnel:agent_detail", args=[contrat.agent_id])
    return redirect(suite)