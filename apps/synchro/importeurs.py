from django.db import models

from apps.organisation.models import Service
from apps.personnel.models import PersonnelPermanent, Statut

from . import configuration

VALEURS_VRAIES = {"true", "t", "1", "oui", "o", "vrai", "actif"}


def _texte(valeur):
    return str(valeur).strip() if valeur is not None else ""


def _ignorer(resultat, message):
    resultat["ignores"] += 1
    resultat["erreurs"].append(message)


def _niveau_defaut_modele():
    champ = PersonnelPermanent._meta.get_field("niveau")
    if champ.has_default() and not callable(champ.default):
        return champ.default
    if isinstance(champ, models.IntegerField):
        return 1
    return "1"


def _resoudre_niveau(ligne):
    champ = PersonnelPermanent._meta.get_field("niveau")
    est_entier = isinstance(champ, models.IntegerField)
    valeur_brute = ligne.get("niveau")

    if valeur_brute is not None and str(valeur_brute).strip() != "":
        if isinstance(valeur_brute, int) and not isinstance(valeur_brute, bool):
            return valeur_brute if est_entier else str(valeur_brute)
        texte = str(valeur_brute).strip()
        if est_entier:
            try:
                return int(texte)
            except ValueError:
                return _niveau_defaut_modele()
        return texte

    return _niveau_defaut_modele()


def importer_permanents(lignes):
    resultat = {"crees": 0, "modifies": 0, "ignores": 0, "erreurs": []}
    services = {s.code.upper(): s for s in Service.objects.all()}

    for numero, ligne in enumerate(lignes, start=1):
        matricule = _texte(ligne.get("matricule"))

        nom = _texte(ligne.get("nom"))
        if not matricule or not nom:
            _ignorer(resultat, f"ligne {numero} : matricule ou nom manquant")
            continue

        code_source = _texte(ligne.get("service")).upper()
        code = configuration.CORRESPONDANCE_SERVICES.get(code_source, code_source).upper()
        service = services.get(code)
        if service is None:
            _ignorer(resultat, f"{matricule} : service inconnu « {_texte(ligne.get('service'))} »")
            continue

        prenom = _texte(ligne.get("prenom"))
        fonction = _texte(ligne.get("fonction"))
        niveau = _resoudre_niveau(ligne)
        niveau_fourni = ligne.get("niveau") is not None and str(ligne.get("niveau")).strip() != ""

        actif = ligne.get("actif")
        statut = (
            Statut.ACTIF
            if actif is None or _texte(actif).lower() in VALEURS_VRAIES
            else Statut.INACTIF
        )

        fiche = (
            PersonnelPermanent.objects.select_related("utilisateur")
            .filter(matricule__iexact=matricule).first()
        )
        email = _texte(ligne.get("email")).lower() or None
        if email and PersonnelPermanent.objects.filter(email__iexact=email).exclude(
            pk=getattr(fiche, "pk", None)
        ).exists():
            resultat["erreurs"].append(f"{matricule} : e-mail déjà utilisé par une autre fiche (ignoré)")
            email = None

        if fiche is None:
            PersonnelPermanent.objects.create(
                matricule=matricule,
                email=email,
                nom=nom,
                prenom=prenom,
                fonction=fonction,
                niveau=niveau,
                service=service,
                statut=statut,
            )
            resultat["crees"] += 1
            continue

        compte = fiche.utilisateur
        en_attente = bool(compte and compte.en_attente)   # une demande en attente n'est jamais activée ici
        valeurs = {"nom": nom, "prenom": prenom, "fonction": fonction, "service": service}
        if niveau_fourni or not getattr(fiche, "niveau", None):
            valeurs["niveau"] = niveau
        if not en_attente:
            valeurs["statut"] = statut

        modifie = False
        for champ, valeur in valeurs.items():
            if getattr(fiche, champ) != valeur:
                setattr(fiche, champ, valeur)
                modifie = True
        if email and not fiche.email:
            fiche.email = email
            modifie = True

        if modifie:
            fiche.save()
            resultat["modifies"] += 1
            # Départ de l'entreprise : le compte est bloqué
            if compte and not en_attente and fiche.statut == Statut.INACTIF and compte.is_active:
                compte.is_active = False
                compte.save(update_fields=["is_active"])

    return resultat