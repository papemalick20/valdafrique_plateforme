from django.shortcuts import redirect
from django.urls import reverse


class MotDePasseTemporaireMiddleware:
    """Tant que le mot de passe temporaire n'est pas remplacé, seule la page de changement est accessible."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utilisateur = request.user
        if utilisateur.is_authenticated and getattr(utilisateur, "doit_changer_mot_de_passe", False):
            autorisees = {reverse("changer_mot_de_passe"), reverse("deconnexion")}
            if request.path not in autorisees and not request.path.startswith("/static/"):
                return redirect("changer_mot_de_passe")
        return self.get_response(request)