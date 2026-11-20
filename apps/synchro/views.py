from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from apps.accounts.permissions import AdministrateurMixin
from apps.personnel.mixins import GrilleMixin

from . import moteur
from .models import SyncLog


class SynchroListeView(AdministrateurMixin, GrilleMixin, ListView):
    model = SyncLog
    template_name = "synchro/liste.html"
    tris = {"date": ("date_execution",), "declenchement": ("declencheur",), "statut": ("statut",)}
    tri_par_defaut = ("-date_execution",)

    def get_queryset(self):
        return self.ordonner(SyncLog.objects.select_related("utilisateur"))

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["source_configuree"] = moteur.source_configuree()
        contexte["derniere"] = SyncLog.objects.exclude(source__contains="simulation").first()
        return contexte


@login_required
@require_POST
def lancer_synchro(request):
    if not request.user.est_administrateur:
        raise PermissionDenied
    simuler = request.POST.get("mode") == "simulation"
    journal = moteur.lancer(declencheur=SyncLog.Declencheur.MANUEL,
                            utilisateur=request.user, simuler=simuler)
    resume = (f"{journal.nb_lignes} ligne(s) lue(s), {journal.nb_crees} créée(s), "
              f"{journal.nb_modifies} modifiée(s), {journal.nb_ignores} ignorée(s).")
    if journal.statut == SyncLog.Statut.SUCCES:
        messages.success(request, ("Simulation terminée : " if simuler else "Synchronisation terminée : ") + resume)
    elif journal.statut == SyncLog.Statut.PARTIEL:
        messages.warning(request, "Terminée avec des lignes ignorées : " + resume)
    else:
        messages.error(request, f"Échec : {journal.message_erreur}")
    return redirect("synchro:liste")