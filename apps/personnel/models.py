from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from simple_history.models import HistoricalRecords


class Statut(models.TextChoices):
    ACTIF = "ACTIF", "Actif"
    INACTIF = "INACTIF", "Inactif"


class Personne(models.Model):
    """Champs communs à tous les types de personnel."""

    nom = models.CharField("nom", max_length=100)
    prenom = models.CharField("prénom", max_length=100)
    service = models.ForeignKey(
        "organisation.Service",
        verbose_name="service d'affectation",
        on_delete=models.PROTECT,
    )
    statut = models.CharField(
        "statut", max_length=10, choices=Statut.choices, default=Statut.ACTIF
    )
    date_creation = models.DateTimeField("date de création", auto_now_add=True)
    date_modification = models.DateTimeField("dernière modification", auto_now=True)

    class Meta:
        abstract = True
        ordering = ["nom", "prenom"]

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}"


class PersonnelPermanent(Personne):
    """Employé de Valdafrique (directeur, RH, etc.)."""

    matricule = models.CharField("matricule", max_length=30, unique=True)
    fonction = models.CharField("fonction", max_length=150, blank=True)
    utilisateur = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="compte utilisateur",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fiche_personnel",
    )
    historique = HistoricalRecords()

    class Meta(Personne.Meta):
        verbose_name = "personnel permanent"
        verbose_name_plural = "personnels permanents"

    def __str__(self):
        return f"{self.nom_complet} ({self.matricule})"


class AgentExterne(Personne):
    """Agent journalier ou journalier permanent (prestataire)."""

    class TypeAgent(models.TextChoices):
        JOURNALIER = "JOURNALIER", "Journalier"
        PERMANENT = "PERMANENT", "Journalier permanent (prestataire)"

    numero_piece = models.CharField("numéro de pièce", max_length=30, unique=True)
    type_agent = models.CharField(
        "type", max_length=12, choices=TypeAgent.choices, default=TypeAgent.JOURNALIER
    )
    date_debut = models.DateField("date de début", null=True, blank=True)
    societe = models.CharField("société", max_length=150, blank=True)
    historique = HistoricalRecords()

    class Meta(Personne.Meta):
        verbose_name = "agent externe"
        verbose_name_plural = "agents externes"

    def __str__(self):
        return f"{self.nom_complet} ({self.numero_piece})"

    def clean(self):
        # Les journaliers ne sont affectés qu'aux services qui en acceptent
        if self.service_id and not self.service.accepte_journaliers:
            raise ValidationError(
                {"service": "Ce service n'accepte pas d'agents journaliers "
                            "(Production, Magasin ou Laboratoire uniquement)."}
            )

    @property
    def est_prestataire(self):
        return self.type_agent == self.TypeAgent.PERMANENT

    def promouvoir(self):
        """Passe un journalier en journalier permanent (prestataire)."""
        self.type_agent = self.TypeAgent.PERMANENT
        self.save()


class Stagiaire(Personne):
    email = models.EmailField("adresse e-mail", unique=True)
    etablissement = models.CharField("établissement", max_length=200)
    date_debut = models.DateField("début du stage", null=True, blank=True)
    date_fin = models.DateField("fin du stage", null=True, blank=True)
    historique = HistoricalRecords()

    class Meta(Personne.Meta):
        verbose_name = "stagiaire"
        verbose_name_plural = "stagiaires"

    def __str__(self):
        return f"{self.nom_complet} ({self.etablissement})"

    def clean(self):
        if self.date_debut and self.date_fin and self.date_fin < self.date_debut:
            raise ValidationError(
                {"date_fin": "La date de fin ne peut pas précéder la date de début."}
            )