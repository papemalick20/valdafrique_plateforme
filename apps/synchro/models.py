from django.conf import settings
from django.db import models


class SyncLog(models.Model):
    """Trace de chaque synchronisation avec la base source de Valdafrique."""

    class Statut(models.TextChoices):
        SUCCES = "SUCCES", "Succès"
        PARTIEL = "PARTIEL", "Partiel"
        ECHEC = "ECHEC", "Échec"

    class Declencheur(models.TextChoices):
        AUTO = "AUTO", "Automatique"
        MANUEL = "MANUEL", "Manuel"

    date_execution = models.DateTimeField("date d'exécution", auto_now_add=True, db_index=True)
    source = models.CharField("source", max_length=150)
    nb_lignes = models.PositiveIntegerField("lignes transférées", default=0)
    nb_crees = models.PositiveIntegerField("fiches créées", default=0)
    nb_modifies = models.PositiveIntegerField("fiches modifiées", default=0)
    nb_ignores = models.PositiveIntegerField("lignes ignorées", default=0)
    statut = models.CharField("statut", max_length=10, choices=Statut.choices)
    declencheur = models.CharField(
        "déclenchement", max_length=10, choices=Declencheur.choices, default=Declencheur.AUTO
    )
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="lancée par", on_delete=models.SET_NULL,
        null=True, blank=True,
    )
    duree_secondes = models.FloatField("durée (secondes)", null=True, blank=True)
    message_erreur = models.TextField("message d'erreur", blank=True)

    class Meta:
        verbose_name = "synchronisation"
        verbose_name_plural = "synchronisations"
        ordering = ["-date_execution"]

    def __str__(self):
        return f"{self.date_execution:%d/%m/%Y %H:%M} · {self.source} · {self.get_statut_display()}"