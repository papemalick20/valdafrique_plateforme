from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class IdentifiantBackend(ModelBackend):
    """Connexion avec un matricule ou une adresse e-mail, toujours avec un mot de passe."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        identifiant = (username or kwargs.get("email") or "").strip()
        if not identifiant or password is None:
            return None

        Utilisateur = get_user_model()
        champ = "email__iexact" if "@" in identifiant else "matricule__iexact"
        try:
            utilisateur = Utilisateur.objects.get(**{champ: identifiant})
        except (Utilisateur.DoesNotExist, Utilisateur.MultipleObjectsReturned):
            Utilisateur().set_password(password)  # même durée de réponse si le compte n'existe pas
            return None

        if utilisateur.check_password(password) and self.user_can_authenticate(utilisateur):
            return utilisateur
        return None