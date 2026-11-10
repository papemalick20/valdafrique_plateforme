from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def url_page(context, **modifications):
    """Adresse courante avec certains paramètres changés : {% url_page page=3 %}.
    Une valeur None retire le paramètre ; les filtres et le tri sont conservés."""
    parametres = context["request"].GET.copy()
    for cle, valeur in modifications.items():
        if valeur is None:
            parametres.pop(cle, None)
        else:
            parametres[cle] = valeur
    return "?" + parametres.urlencode()


@register.inclusion_tag("partials/en_tete_tri.html", takes_context=True)
def en_tete_tri(context, libelle, champ):
    """En-tête de colonne cliquable : {% en_tete_tri "Nom" "nom" %}."""
    request = context["request"]
    courant = request.GET.get("tri", "")
    if courant == champ:
        suivant, sens = f"-{champ}", "asc"
    else:
        suivant, sens = champ, ("desc" if courant == f"-{champ}" else "")
    parametres = request.GET.copy()
    parametres["tri"] = suivant
    parametres.pop("page", None)                # un nouveau tri revient à la page 1
    return {"libelle": libelle, "url": "?" + parametres.urlencode(), "sens": sens}