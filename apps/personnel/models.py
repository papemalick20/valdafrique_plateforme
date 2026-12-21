import calendar
from datetime import date, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from simple_history.models import HistoricalRecords
from django.db.models.functions import Lower
from datetime import date

def ajouter_mois(jour, mois):
    """Ajoute `mois` mois à une date (le jour est ramené à la fin du mois si besoin)."""
    index = jour.month - 1 + mois
    annee = jour.year + index // 12
    numero_mois = index % 12 + 1
    numero_jour = min(jour.day, calendar.monthrange(annee, numero_mois)[1])
    return date(annee, numero_mois, numero_jour)


def calculer_fin_stage(date_debut, duree_mois):
    """Date de fin d'un stage : début + durée, jour de début inclus."""
    return ajouter_mois(date_debut, duree_mois) - timedelta(days=1)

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


class Sexe(models.TextChoices):
    MASCULIN = "M", "Masculin"
    FEMININ = "F", "Féminin"


class SituationFamiliale(models.TextChoices):
    CELIBATAIRE = "C", "Célibataire"
    MARIE = "M", "Marié(e)"
    DIVORCE = "D", "Divorcé(e)"
    VEUF = "V", "Veuf(ve)"


class Remuneration(models.TextChoices):
    HORAIRE = "H", "Horaire"
    MENSUEL = "M", "Mensuel"


class Religion(models.Model):
    """Liste des religions, gérée par l'Administrateur et le RH."""

    nom = models.CharField("religion", max_length=100)
    actif = models.BooleanField("active", default=True)
    date_creation = models.DateTimeField("date de création", auto_now_add=True)
    historique = HistoricalRecords()

    class Meta:
        verbose_name = "religion"
        verbose_name_plural = "religions"
        ordering = ["nom"]
        constraints = [models.UniqueConstraint(Lower("nom"), name="religion_nom_unique")]

    def __str__(self):
        return self.nom
    
class PersonnelPermanent(Personne):
    """Employé de Valdafrique (directeur, RH, etc.)."""
    GRADE_CHOICES = [
        ('5ème', '5ème'),
        ('6ème', '6ème'),
        ('7ème', '7ème'),
        ('8ème', '8ème'),
        ('M1', 'M1'),
        ('M2', 'M2'),
        ('M3', 'M3'),
        ('M4', 'M4'),
        ('P1A', 'P1A'),
        ('P1B', 'P1B'),
        ('P2A', 'P2A'),
    ]

    NIVEAU_CHOICES = [
        ('Niv. primaire', 'Niv. primaire'),
        ('Cepe', 'CEPE'),
        ('Niv. Bac', 'Niveau Bac'),
        ('Bac +', 'Bac +'),
        ('BTS', 'BTS'),
        ('Master 2', 'Master 2'),
        ('Doctorat', 'Doctorat'),
    ]

    matricule = models.CharField("matricule", max_length=30, unique=True)
    fonction = models.CharField("fonction", max_length=150, blank=True)

    # --- État civil ---
    sexe = models.CharField("sexe", max_length=1, choices=Sexe.choices, blank=True)
    date_naissance = models.DateField("date de naissance", null=True, blank=True)
    lieu_naissance = models.CharField("lieu de naissance", max_length=150, blank=True)
    situation_familiale = models.CharField(
        "situation familiale", max_length=1, choices=SituationFamiliale.choices, blank=True
    )
    nombre_enfants = models.PositiveSmallIntegerField("nombre d'enfants", default=0)
    religion = models.ForeignKey(
        Religion,
        verbose_name="religion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="personnels",
    )

    # --- Emploi ---
    grade = models.CharField(
        max_length=50,
        choices=GRADE_CHOICES,
        null=True,
        blank=True,
        default="",
        verbose_name="Grade",
    )
    niveau = models.CharField(
        max_length=100,
        choices=NIVEAU_CHOICES,
        null=True,
        blank=True,
        verbose_name="Niveau",
    )
    type_remuneration = models.CharField(
        "statut (horaire / mensuel)", max_length=1, choices=Remuneration.choices, blank=True
    )
    date_entree = models.DateField("date d'entrée", null=True, blank=True)
    date_fin_exoneration = models.DateField("fin d'exonération", null=True, blank=True)
    presence = models.CharField("présence", max_length=50, blank=True)
    carriere = models.TextField("carrière", blank=True)

    email = models.EmailField("adresse e-mail professionnelle", unique=True, null=True, blank=True)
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

    @property
    def age(self):
        if not self.date_naissance:
            return None
        aujourdhui = timezone.localdate()
        n = self.date_naissance
        return aujourdhui.year - n.year - ((aujourdhui.month, aujourdhui.day) < (n.month, n.day))

    @property
    def carriere_restante(self):
        """Années restantes avant l'âge de départ (60 ans)."""
        age_actuel = self.age
        if age_actuel is None:
            return None
        return max(0, 60 - age_actuel)

    @property
    def presence_calculee(self):
        """Retourne l'ancienneté en années (arrondie à 2 décimales) à partir de date_entree."""
        if self.date_entree:
            jours = max((timezone.localdate() - self.date_entree).days, 0)
            return round(jours / 365.25, 2)
        if self.presence:
            try:
                return round(float(str(self.presence).replace(",", ".")), 2)
            except ValueError:
                return self.presence
        return None

    def clean(self):
        aujourdhui = timezone.localdate()
        if self.date_naissance and self.date_naissance > aujourdhui:
            raise ValidationError({"date_naissance": "La date de naissance ne peut pas être dans le futur."})
        if self.date_naissance and self.date_entree and self.date_entree < self.date_naissance:
            raise ValidationError({"date_entree": "La date d'entrée précède la date de naissance."})
        if self.date_entree and self.date_fin_exoneration and self.date_fin_exoneration < self.date_entree:
            raise ValidationError({"date_fin_exoneration": "La fin d'exonération précède la date d'entrée."})

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower() or None
        aujourdhui = timezone.localdate()

        # Ancienneté / présence
        if self.date_entree:
            jours = max((aujourdhui - self.date_entree).days, 0)
            self.presence = str(round(jours / 365.25, 2))

        # Carrière (60 - âge) et passage à la retraite
        age_actuel = self.age
        if age_actuel is not None:
            restant = max(0, 60 - age_actuel)
            unite = "an" if restant <= 1 else "ans"
            self.carriere = f"{restant} {unite}"
            if age_actuel >= 60 and self.statut == 'ACTIF':
                self.statut = 'INACTIF'
                if self.utilisateur and self.utilisateur.is_active:
                    self.utilisateur.is_active = False
                    self.utilisateur.save(update_fields=['is_active'])
        else:
            self.carriere = ""

        super().save(*args, **kwargs)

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
    cree_par = models.ForeignKey(
    settings.AUTH_USER_MODEL, verbose_name="ajouté par", on_delete=models.SET_NULL,
    null=True, blank=True, editable=False, related_name="agents_ajoutes",
    )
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
                            "(Production, Magasin, Laboratoire ou Maintenance uniquement)."}
            )

    @property
    def est_prestataire(self):
        return self.type_agent == self.TypeAgent.PERMANENT

    def promouvoir(self):
        """Passe un journalier en journalier permanent (prestataire)."""
        self.type_agent = self.TypeAgent.PERMANENT
        self.save()
        
    @property
    def dernier_contrat(self):
        """Contrat le plus récent (fonctionne aussi avec prefetch_related)."""
        contrats = list(self.contrats.all())
        return max(contrats, key=lambda c: c.date_debut) if contrats else None


class Stagiaire(Personne):
    class Duree(models.IntegerChoices):
        UN_MOIS = 1, "1 mois"
        DEUX_MOIS = 2, "2 mois"
        TROIS_MOIS = 3, "3 mois"
        QUATRE_MOIS = 4, "4 mois"
        CINQ_MOIS = 5, "5 mois"
        SIX_MOIS = 6, "6 mois"

    email = models.EmailField("adresse e-mail", unique=True)
    etablissement = models.CharField("établissement", max_length=200)
    
    duree_mois = models.PositiveSmallIntegerField("durée du stage", choices=Duree.choices)
    date_debut = models.DateField("début du stage", default=timezone.localdate)
    date_fin = models.DateField("fin du stage", null=True, blank=True, editable=False)
    nb_renouvellements = models.PositiveSmallIntegerField(
        "renouvellements", default=0, editable=False
    )

    cree_par = models.ForeignKey(
    settings.AUTH_USER_MODEL, verbose_name="ajouté par", on_delete=models.SET_NULL,
    null=True, blank=True, editable=False, related_name="stagiaires_ajoutes",
    )
    historique = HistoricalRecords()

    class Meta(Personne.Meta):
        verbose_name = "stagiaire"
        verbose_name_plural = "stagiaires"

    def __str__(self):
        return f"{self.nom_complet} ({self.etablissement})"

    def save(self, *args, **kwargs):
        # La date de fin est calculée à la création du stage
        if not self.date_fin and self.date_debut and self.duree_mois:
            self.date_fin = calculer_fin_stage(self.date_debut, self.duree_mois)
        super().save(*args, **kwargs)

    @property
    def situation(self):
        jour = timezone.localdate()
        if self.date_debut and jour < self.date_debut:
            return "À venir"
        if self.date_fin and jour > self.date_fin:
            return "Terminé"
        return "En cours"

    @property
    def jours_restants(self):
        if not self.date_fin:
            return None
        return max(0, (self.date_fin - timezone.localdate()).days)

    @property
    def progression(self):
        """Part du stage déjà écoulée, de 0 à 100."""
        if not (self.date_debut and self.date_fin):
            return 0
        total = (self.date_fin - self.date_debut).days + 1
        ecoules = (timezone.localdate() - self.date_debut).days + 1
        return max(0, min(100, round(100 * ecoules / total)))

    @property
    def texte_progression(self):
        situation = self.situation
        if situation == "Terminé":
            return "Stage terminé"
        if situation == "À venir":
            return f"Commence le {self.date_debut:%d/%m/%Y}"
        reste = self.jours_restants
        if reste == 0:
            return "Dernier jour"
        return f"{reste} jour{'s' if reste > 1 else ''} restant{'s' if reste > 1 else ''}"

    @property
    def couleur_progression(self):
        if self.situation == "Terminé":
            return "gris"
        if self.situation == "À venir":
            return "bleu"
        return "ambre" if (self.jours_restants or 0) <= 7 else "vert"


class RenouvellementStage(models.Model):
    """Prolongation d'un stage : une ligne par renouvellement."""

    stagiaire = models.ForeignKey(
        Stagiaire, verbose_name="stagiaire", on_delete=models.PROTECT,
        related_name="renouvellements",
    )
    duree_mois = models.PositiveSmallIntegerField(
        "durée du renouvellement", choices=Stagiaire.Duree.choices
    )
    date_debut = models.DateField("début du renouvellement")
    date_fin = models.DateField("fin du renouvellement")
    motif = models.TextField("motif", blank=True)
    valide_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="validé par",
        on_delete=models.SET_NULL, null=True, blank=True,
    )
    date_creation = models.DateTimeField("date de création", auto_now_add=True)

    class Meta:
        verbose_name = "renouvellement de stage"
        verbose_name_plural = "renouvellements de stage"
        ordering = ["date_debut"]

    def __str__(self):
        return f"{self.stagiaire.nom_complet} : {self.date_debut} → {self.date_fin}"