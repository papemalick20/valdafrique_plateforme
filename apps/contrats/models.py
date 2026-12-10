from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords


def duree_par_defaut():
    return getattr(settings, "DUREE_CONTRAT_JOURNALIER", 4)


class ContratQuerySet(models.QuerySet):
    def en_cours(self, jour=None):
        jour = jour or timezone.localdate()
        return self.filter(date_debut__lte=jour, date_fin__gte=jour)

    def expires(self, jour=None):
        return self.filter(date_fin__lt=jour or timezone.localdate())

    def expirent_bientot(self, jours=1, jour=None):
        """Contrats qui se terminent dans les `jours` prochains jours (alerte)."""
        jour = jour or timezone.localdate()
        return self.filter(date_fin__gte=jour, date_fin__lte=jour + timedelta(days=jours))


class ContratJournalier(models.Model):
    agent = models.ForeignKey(
        "personnel.AgentExterne",
        verbose_name="agent journalier",
        on_delete=models.PROTECT,
        related_name="contrats",
        limit_choices_to={"type_agent": "JOURNALIER"},
    )
    date_debut = models.DateField("date de début")
    date_fin = models.DateField(
        "date de fin", blank=True,
        help_text="Calculée automatiquement si elle est laissée vide.",
    )
    nb_jours_effectues = models.PositiveSmallIntegerField("jours effectués", default=0)
    nb_heures_sup = models.DecimalField(
        "heures supplémentaires", max_digits=5, decimal_places=2, default=0
    )

    # Renouvellement
    contrat_precedent = models.OneToOneField(
        "self", verbose_name="contrat renouvelé", on_delete=models.PROTECT,
        null=True, blank=True, related_name="renouvellement",
    )
    motif_renouvellement = models.TextField("motif du renouvellement", blank=True)
    valide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="validé par", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="contrats_valides",
    )
    date_validation = models.DateTimeField("date de validation", null=True, blank=True)

    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="créé par", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="contrats_crees",
    )
    date_creation = models.DateTimeField("date de création", auto_now_add=True)

    objects = ContratQuerySet.as_manager()
    historique = HistoricalRecords()

    class Meta:
        verbose_name = "contrat journalier"
        verbose_name_plural = "contrats journaliers"
        ordering = ["-date_debut"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(date_fin__gte=models.F("date_debut")),
                name="contrat_fin_apres_debut",
            ),
        ]

    def __str__(self):
        return f"{self.agent.nom_complet} : {self.date_debut} → {self.date_fin}"

    @staticmethod
    def calculer_date_fin(date_debut):
        # 4 jours, jour de début inclus : du lundi au jeudi, par exemple
        return date_debut + timedelta(days=duree_par_defaut() - 1)

    @property
    def duree_jours(self):
        return (self.date_fin - self.date_debut).days + 1

    @property
    def statut(self):
        jour = timezone.localdate()
        if jour < self.date_debut:
            return "À venir"
        if jour > self.date_fin:
            return "Expiré"
        return "En cours"

    @property
    def progression_jours(self):
        duree = self.duree_jours
        return min(100, round(100 * self.nb_jours_effectues / duree)) if duree else 0

    @property
    def texte_progression(self):
        return f"{self.nb_jours_effectues}/{self.duree_jours} jours"

    @property
    def couleur_progression(self):
        return {"Expiré": "gris", "À venir": "bleu"}.get(self.statut, "vert")

    def clean(self):
        if self.date_debut and not self.date_fin:
            self.date_fin = self.calculer_date_fin(self.date_debut)

        if not (self.agent_id and self.date_debut and self.date_fin):
            return

        if self.agent.est_prestataire:
            raise ValidationError(
                {"agent": "Un journalier permanent (prestataire) n'a pas de contrat de 4 jours."}
            )
        if self.date_fin < self.date_debut:
            raise ValidationError({"date_fin": "La date de fin précède la date de début."})
        if self.nb_jours_effectues > self.duree_jours:
            raise ValidationError(
                {"nb_jours_effectues": f"Le contrat dure {self.duree_jours} jour(s) au maximum."}
            )

        chevauche = ContratJournalier.objects.filter(
            agent=self.agent,
            date_debut__lte=self.date_fin,
            date_fin__gte=self.date_debut,
        ).exclude(pk=self.pk)
        if chevauche.exists():
            raise ValidationError("Cet agent a déjà un contrat sur cette période.")

        if self.contrat_precedent_id:
            if self.contrat_precedent.agent_id != self.agent_id:
                raise ValidationError(
                    {"contrat_precedent": "Le contrat renouvelé doit concerner le même agent."}
                )
            if not self.motif_renouvellement.strip():
                raise ValidationError(
                    {"motif_renouvellement": "Le motif est obligatoire pour un renouvellement."}
                )

    def save(self, *args, **kwargs):
        if self.date_debut and not self.date_fin:
            self.date_fin = self.calculer_date_fin(self.date_debut)
        super().save(*args, **kwargs)