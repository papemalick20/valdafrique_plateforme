from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from .managers import UtilisateurManager


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    """Personne qui se connecte à la plateforme."""

    class Role(models.TextChoices):
        ADMINISTRATEUR = "ADMIN", "Administrateur"
        AGENT_RH = "RH", "Agent RH"
        RESPONSABLE = "RESP", "Responsable de service"
        CONSULTATION = "CONSULT", "Consultation"
        

    email = models.EmailField("adresse e-mail", unique=True)
    #numero_piece = models.CharField("numéro de pièce", max_length=30, unique=True)
    matricule = models.CharField(
        "matricule", max_length=30, unique=True, null=True, blank=True,
        help_text = "Identifiant de connexion du personnel permanent.",
    )
    nom = models.CharField("nom", max_length=100)
    prenom = models.CharField("prénom", max_length=100)
    role = models.CharField(
        "rôle", max_length=10, choices=Role.choices, default=Role.CONSULTATION,
        help_text="« Responsable de service » est attribué automatiquement lorsque la personne "
                  "est désignée responsable d'un service (Administration, Services).",
    )
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès à l'administration Django", default=False)
    en_attente = models.BooleanField(
        "en attente de validation", default=False,
        help_text="Demande de compte à valider par l'Administrateur ou le RH.",
    )

    doit_changer_mot_de_passe = models.BooleanField("doit changer son mot de passe", default=False)
    reinitialisation_demandee = models.DateTimeField(
        "réinitialisation demandée le", null=True, blank=True
    )
    date_creation = models.DateTimeField("date de création", default=timezone.now)

    objects = UtilisateurManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nom", "prenom"]

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["nom", "prenom"]

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.get_role_display()})"

    def clean(self):
        super().clean()
        if not self.matricule and not self.is_superuser:
            raise ValidationError(
                {"matricule": "Le matricule est obligatoire pour le personnel permanent."}
            )

    def save(self, *args, **kwargs):
        # Une chaîne vide devient NULL (sinon deux comptes sans matricule entreraient en conflit)
        self.matricule = (self.matricule or "").strip() or None
        # Un administrateur accède à l'administration Django
        if self.role == self.Role.ADMINISTRATEUR:
            self.is_staff = True
        super().save(*args, **kwargs)

    @property
    def est_administrateur(self):
        return self.role == self.Role.ADMINISTRATEUR

    # @property
    # def est_stagiaire(self):
    #     return self.role == self.Role.STAGIAIRE

    @property
    def peut_modifier(self):
        """Droit de créer et modifier : Administrateur et Agent RH uniquement."""
        return self.role in (self.Role.ADMINISTRATEUR, self.Role.AGENT_RH)
        
        # 2. Sinon, on vérifie directement s'il gère des services (SANS appeler services_stagiaires)
        from .permissions import services_geres
        return services_geres(self).exists()



        # numero_piece = models.CharField("numéro de pièce", max_length=30, unique=True)

    @property
    def peut_ajouter_stagiaires(self):
        """Administrateur, Agent RH, ou responsable d'au moins un service."""
        from .permissions import services_stagiaires
        return services_stagiaires(self).exists()

    @property
    def peut_ajouter_agents(self):
        """Administrateur, Agent RH, ou responsable d'un service qui accepte des journaliers."""
        from .permissions import services_agents
        return services_agents(self).exists()

    
    @property
    def acces_agents(self):
        """Journaliers, prestataires et contrats : tous les rôles, sauf un responsable
        dont aucun service n'accueille de journaliers."""
        if self.role != self.Role.RESPONSABLE:
            return True
        from .permissions import services_agents
        return services_agents(self).exists()