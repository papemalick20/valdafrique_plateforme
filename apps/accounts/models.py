from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from .managers import UtilisateurManager


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    """Personne qui se connecte à la plateforme."""

    class Role(models.TextChoices):
        ADMINISTRATEUR = "ADMIN", "Administrateur"
        AGENT_RH = "RH", "Agent RH"
        CONSULTATION = "CONSULT", "Consultation"

    email = models.EmailField("adresse e-mail", unique=True)
    numero_piece = models.CharField("numéro de pièce", max_length=30, unique=True)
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
    REQUIRED_FIELDS = ["numero_piece", "nom", "prenom"]

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["nom", "prenom"]

    def __str__(self):
        return f"{self.prenom} {self.nom} ({self.get_role_display()})"

    def save(self, *args, **kwargs):
        # Un administrateur accède à l'administration Django
        if self.role == self.Role.ADMINISTRATEUR:
            self.is_staff = True
        super().save(*args, **kwargs)

    @property
    def est_administrateur(self):
        return self.role == self.Role.ADMINISTRATEUR

    @property
    def peut_modifier(self):
        """Droit de créer et modifier (Administrateur et Agent RH)."""
        return self.role in (self.Role.ADMINISTRATEUR, self.Role.AGENT_RH)