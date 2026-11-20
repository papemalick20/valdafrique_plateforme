from datetime import timedelta

from django.utils import timezone
from django_filters.views import FilterView

from apps.accounts.permissions import AdministrateurMixin
from apps.personnel.mixins import GrilleMixin

from .filters import AuditLogFilter
from .models import AuditLog


class AuditListeView(AdministrateurMixin, GrilleMixin, FilterView):
    model = AuditLog
    filterset_class = AuditLogFilter
    template_name = "audit/liste.html"
    taille_par_defaut = 25
    tris = {
        "date": ("date",),
        "utilisateur": ("utilisateur_email",),
        "action": ("action",),
    }
    tri_par_defaut = ("-date",)

    def get_queryset(self):
        return self.ordonner(AuditLog.objects.all())

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        depuis = timezone.now() - timedelta(hours=24)
        contexte["echecs_24h"] = AuditLog.objects.filter(
            action=AuditLog.Action.ECHEC_CONNEXION, date__gte=depuis
        ).count()
        return contexte