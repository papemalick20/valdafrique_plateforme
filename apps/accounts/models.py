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
        CONSULTATION = "CONSULT", "Consultation"
        STAGIAIRE = "STAGIAIRE", "Stagiaire"

    email = models.EmailField("adresse e-mail", unique=True)
    #numero_piece = models.CharField("numéro de pièce", max_length=30, unique=True)
    matricule = models.CharField(
        "matricule", max_length=30, unique=True, null=True, blank=True,
        help_text="Réservé au personnel permanent. Un stagiaire n'a pas de matricule.",
    )
    nom = models.CharField("nom", max_length=100)
    prenom = models.CharField("prénom", max_length=100)
    role = models.CharField(
        "rôle", max_length=10, choices=Role.choices, default=Role.CONSULTATION
    )
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès à l'administration Django", default=False)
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
        if self.role == self.Role.STAGIAIRE:
            if self.matricule:
                raise ValidationError({"matricule": "Un stagiaire n'a pas de matricule."})
        elif not self.matricule and not self.is_superuser:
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

    @property
    def est_stagiaire(self):
        return self.role == self.Role.STAGIAIRE

    @property
    def peut_modifier(self):
        """Droit de créer et modifier (Administrateur et Agent RH)."""
        return self.role in (self.Role.ADMINISTRATEUR, self.Role.AGENT_RH)



        # numero_piece = models.CharField("numéro de pièce", max_length=30, unique=True)