from datetime import date
from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def cellule(valeur):
    """Affiche une valeur de rapport : dates en jj/mm/aaaa, nombres sans zéros inutiles, vide en tiret."""
    if valeur is None or valeur == "":
        return "—"
    if isinstance(valeur, date):
        return valeur.strftime("%d/%m/%Y")
    if isinstance(valeur, Decimal):
        return f"{valeur:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return valeur