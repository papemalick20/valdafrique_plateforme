from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    """Journal d'audit : qui a fait quoi, et quand. Les lignes ne sont jamais modifiées."""

    class Action(models.TextChoices):
        CONNEXION = "CONNEXION", "Connexion"
        ECHEC_CONNEXION = "ECHEC_CONNEXION", "Échec de connexion"
        DECONNEXION = "DECONNEXION", "Déconnexion"
        CREATION = "CREATION", "Création"
        MODIFICATION = "MODIFICATION", "Modification"
        DESACTIVATION = "DESACTIVATION", "Désactivation"
        RENOUVELLEMENT = "RENOUVELLEMENT", "Renouvellement de contrat"
        PROMOTION = "PROMOTION", "Promotion en journalier permanent"
        EXPORT = "EXPORT", "Export de données"
        CHANGEMENT_ROLE = "CHANGEMENT_ROLE", "Changement de rôle"
        SYNCHRO = "SYNCHRO", "Synchronisation"

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="utilisateur",
        on_delete=models.SET_NULL, null=True, blank=True, related_name="actions_audit",
    )
    # Copie de l'e-mail, conservée même si le compte est supprimé ou inconnu (échec de connexion)
    utilisateur_email = models.CharField("e-mail", max_length=254, blank=True)
    action = models.CharField("action", max_length=20, choices=Action.choices, db_index=True)
    entite_type = models.CharField("type d'entité", max_length=100, blank=True)
    entite_id = models.CharField("identifiant de l'entité", max_length=50, blank=True)
    description = models.TextField("détail", blank=True)
    adresse_ip = models.GenericIPAddressField("adresse IP", null=True, blank=True)
    date = models.DateTimeField("date", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "entrée du journal d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.date:%d/%m/%Y %H:%M} · {self.utilisateur_email or 'système'} · {self.get_action_display()}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("Le journal d'audit n'est pas modifiable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Le journal d'audit n'est pas supprimable.")