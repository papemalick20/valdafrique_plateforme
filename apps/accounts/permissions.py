from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied


class LectureMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Administrateur, Agent RH et Consultation (pas les stagiaires)."""

    def test_func(self):
        return not self.request.user.est_stagiaire


class EcritureMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Administrateur et Agent RH : création et modification."""

    def test_func(self):
        return self.request.user.peut_modifier


def ecriture_requise(vue):
    """Même règle pour une vue-fonction."""
    @wraps(vue)
    def enveloppe(request, *args, **kwargs):
        if not request.user.peut_modifier:
            raise PermissionDenied
        return vue(request, *args, **kwargs)
    return login_required(enveloppe)