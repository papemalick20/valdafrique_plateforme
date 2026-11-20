from django.core.exceptions import ValidationError
from django.db import models


class Service(models.Model):
    """Service ou direction de l'organigramme de Valdafrique."""

    code = models.CharField("code", max_length=20, unique=True)
    nom = models.CharField("nom", max_length=150, unique=True)
    parent = models.ForeignKey(
        "self",
        verbose_name="direction de rattachement",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sous_services",
    )
    responsable = models.ForeignKey(
        "personnel.PersonnelPermanent",
        verbose_name="responsable",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="services_diriges",
    )
    accepte_journaliers = models.BooleanField("accepte des journaliers", default=False)
    actif = models.BooleanField("actif", default=True)

    class Meta:
        verbose_name = "service"
        verbose_name_plural = "services"
        ordering = ["nom"]

    def __str__(self):
        return self.nom

    def clean(self):
        # Un service ne peut pas être son propre parent
        if self.parent_id and self.parent_id == self.pk:
            raise ValidationError({"parent": "Un service ne peut pas dépendre de lui-même."})