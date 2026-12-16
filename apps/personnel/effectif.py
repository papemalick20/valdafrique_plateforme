import re
import unicodedata
from collections import Counter
from datetime import date, datetime

from django.core.exceptions import ValidationError

from apps.organisation.models import Service

from . import configuration_effectif
from .models import PersonnelPermanent, Religion, Remuneration, Sexe, SituationFamiliale

# « N° » (numéro de ligne) et « AGE » (calculé) ne sont volontairement pas importés.
CHAMPS = {
    "matricule": "matricule", "noms_et_prenoms": "noms", "date_naissance": "date_naissance",
    "religion": "religion", "sexe": "sexe", "lieu_de_naissance": "lieu_naissance",
    "sit_famille": "situation_familiale", "nbre_enfants": "nombre_enfants", "poste": "fonction",
    "grade": "grade", "dptmt": "departement", "statut_h_m": "type_remuneration",
    "niveau": "niveau", "date_d_entree": "date_entree", "fin_exo": "date_fin_exoneration",
    "presence": "presence", "carriere": "carriere",
}
FORMATS_DATE = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%Y")

NIVEAUX_VALIDES = {
    "Niv. primaire",
    "Cepe",
    "Niv. Bac",
    "Bac +",
    "BTS",
    "Master 2",
    "Doctorat",
}

def lire_religion_nom(valeur):
    t = normaliser(valeur)
    if not t:
        return ""
    if t in ("m", "musulman", "musulmane"):
        return "Musulmane"
    if t in ("c", "chretien", "chretienne", "chretien_ne"):
        return "Chrétienne"
    return texte(valeur).capitalize()

def normaliser(texte):
    """Minuscules, sans accents, mots séparés par « _ » : « DATE D'ENTRÉE » devient date_d_entree."""
    texte = unicodedata.normalize("NFKD", str(texte if texte is not None else ""))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", texte.lower()).strip("_")


def texte(valeur):
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return str(valeur).strip()


def separer_nom_prenom(noms):
    """« DIOP Aminata » devient (DIOP, Aminata). Les mots en majuscules du début forment le nom."""
    mots = (noms or "").split()
    if not mots:
        return "", ""
    n = 0
    while n < len(mots) and mots[n].isupper():
        n += 1
    if n == 0 or n == len(mots):
        n = 1
    return " ".join(mots[:n]), " ".join(mots[n:])


def lire_date(valeur):
    """Retourne (date ou None, lisible ?)."""
    if isinstance(valeur, datetime):
        return valeur.date(), True
    if isinstance(valeur, date):
        return valeur, True
    brut = texte(valeur)
    if not brut:
        return None, True
    for format_date in FORMATS_DATE:
        try:
            return datetime.strptime(brut, format_date).date(), True
        except ValueError:
            continue
    return None, False


def lire_entier(valeur):
    brut = texte(valeur).replace(",", ".")
    try:
        return max(0, int(float(brut))) if brut else None
    except ValueError:
        return None


def lire_sexe(valeur):
    t = normaliser(valeur)
    if t in ("m", "h", "masculin", "homme"):
        return Sexe.MASCULIN
    if t in ("f", "feminin", "femme"):
        return Sexe.FEMININ
    return ""


def lire_situation(valeur):
    t = normaliser(valeur)
    if t.startswith("celib"):
        return SituationFamiliale.CELIBATAIRE
    if t == "m" or t.startswith("mar"):
        return SituationFamiliale.MARIE
    if t == "d" or t.startswith("div"):
        return SituationFamiliale.DIVORCE
    if t == "v" or t.startswith("veu"):
        return SituationFamiliale.VEUF
    return ""


def lire_remuneration(valeur):
    t = normaliser(valeur)
    if t in ("h", "horaire"):
        return Remuneration.HORAIRE
    if t in ("m", "mensuel", "mensualise"):
        return Remuneration.MENSUEL
    return ""


def lire_niveau(valeur):
    t = normaliser(valeur)
    if not t:
        return "Niv. Bac"
    if t in ("niv_primaire", "primaire"):
        return "Niv. primaire"
    if t in (
        "cepe",
        "cepe_3e",
        "3e",
        "troisieme",
        "niv_bfem",
        "bfem",
        "niv_secondaire",
        "secondaire",
    ):
        return "Cepe"
    if t in ("niv_bac", "bac"):
        return "Niv. Bac"
    if t.startswith("bac_") or t in (
        "dut",
        "dts",
        "licence",
        "master_1",
        "ingenieur",
        "commercial",
        "c_ommercial",
    ):
        return "Bac +"
    if t == "bts":
        return "BTS"
    if t == "master_2":
        return "Master 2"
    if t == "doctorat":
        return "Doctorat"
    return "Niv. Bac"


def lire_fichier(chemin, onglet="Personnel"):
    """Lit un fichier .xls ou .xlsx et retourne la liste de ses lignes."""
    if chemin.lower().endswith(".xls"):
        import xlrd

        classeur = xlrd.open_workbook(chemin)
        feuille = (classeur.sheet_by_name(onglet) if onglet in classeur.sheet_names()
                   else classeur.sheet_by_index(0))
        lignes = []
        for i in range(feuille.nrows):
            ligne = []
            for j in range(feuille.ncols):
                cellule = feuille.cell(i, j)
                valeur = cellule.value
                if cellule.ctype == xlrd.XL_CELL_DATE:
                    valeur = xlrd.xldate_as_datetime(valeur, classeur.datemode).date()
                elif cellule.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    valeur = None
                ligne.append(valeur)
            lignes.append(ligne)
        return lignes

    from openpyxl import load_workbook

    classeur = load_workbook(chemin, data_only=True, read_only=True)
    feuille = classeur[onglet] if onglet in classeur.sheet_names else classeur.active
    return [list(ligne) for ligne in feuille.iter_rows(values_only=True)]


def donnees_depuis_lignes(lignes):
    """Repère la ligne d'en-têtes et retourne une liste de dictionnaires {champ: valeur}."""
    for indice, ligne in enumerate(lignes[:15]):
        if "matricule" in [normaliser(c) for c in ligne]:
            entetes = [CHAMPS.get(normaliser(c)) for c in ligne]
            debut = indice + 1
            break
    else:
        raise ValueError("Ligne d'en-têtes introuvable : la colonne « Matricule » est absente.")
    donnees = []
    for ligne in lignes[debut:]:
        if not any(c not in (None, "") for c in ligne):
            continue
        donnees.append({champ: valeur for champ, valeur in zip(entetes, ligne) if champ})
    return donnees


def table_services():
    services = {}
    for service in Service.objects.all():
        services[normaliser(service.code)] = service
        services[normaliser(service.nom)] = service
    for cle, code in configuration_effectif.CORRESPONDANCE_DEPARTEMENTS.items():
        service = services.get(normaliser(code))
        if service:
            services[normaliser(cle)] = service
    return services


def departements(donnees):
    """[(département du fichier, effectif, reconnu ?)]"""
    table = table_services()
    compte = Counter(texte(d.get("departement")) for d in donnees)
    return [(nom or "(vide)", n, normaliser(nom) in table) for nom, n in compte.most_common()]


def importer(donnees, service_defaut=None):
    """Crée ou met à jour les fiches. Une cellule vide n'efface jamais une valeur existante."""
    services = table_services()
    defaut = Service.objects.filter(code__iexact=service_defaut).first() if service_defaut else None
    religions = {normaliser(r.nom): r for r in Religion.objects.all()}
    resultat = {"crees": 0, "modifies": 0, "ignores": 0, "erreurs": [], "departements_inconnus": Counter()}

    def refuser(numero, message):
        resultat["ignores"] += 1
        resultat["erreurs"].append(f"ligne {numero} : {message}")

    for numero, ligne in enumerate(donnees, start=1):
        matricule = texte(ligne.get("matricule"))
        noms = texte(ligne.get("noms"))
        if not matricule or not noms:
            refuser(numero, "matricule ou nom manquant")
            continue
        nom, prenom = separer_nom_prenom(noms)
        alertes = []

        departement = texte(ligne.get("departement"))
        service = services.get(normaliser(departement)) if departement else None
        if departement and service is None:
            resultat["departements_inconnus"][departement] += 1

        fiche = PersonnelPermanent.objects.filter(matricule__iexact=matricule).first()
        if fiche is None:
            service = service or defaut
            if service is None:
                refuser(numero, f"{matricule} : département "
                                + (f"inconnu « {departement} »" if departement else "manquant"))
                continue

        valeurs = {"nom": nom, "prenom": prenom}
        for champ in ("lieu_naissance", "fonction", "grade", "carriere"):
            valeurs[champ] = texte(ligne.get(champ))

        presence_brute = texte(ligne.get("presence"))
        valeurs["niveau"] = lire_niveau(ligne.get("niveau"))

        for champ in ("date_naissance", "date_entree", "date_fin_exoneration"):
            valeur, lisible = lire_date(ligne.get(champ))
            valeurs[champ] = valeur
            if not lisible:
                alertes.append(f"date illisible ignorée ({champ})")

        date_entree_effective = valeurs.get("date_entree") or (fiche.date_entree if fiche else None)
        if date_entree_effective:
            jours = max((date.today() - date_entree_effective).days, 0)
            valeurs["presence"] = str(round(jours / 365.25, 2))
        elif presence_brute:
            try:
                valeurs["presence"] = str(round(float(presence_brute.replace(",", ".")), 2))
            except ValueError:
                valeurs["presence"] = presence_brute

        for champ, lecteur in (("sexe", lire_sexe), ("situation_familiale", lire_situation),
                               ("type_remuneration", lire_remuneration)):
            valeurs[champ] = lecteur(ligne.get(champ))
            if texte(ligne.get(champ)) and not valeurs[champ] and not (
                champ == "type_remuneration" and normaliser(ligne.get(champ)) == "c"
            ):
                alertes.append(f"valeur non reconnue ignorée ({champ} : « {texte(ligne.get(champ))} »)")
        valeurs["nombre_enfants"] = lire_entier(ligne.get("nombre_enfants"))

        nom_religion = lire_religion_nom(ligne.get("religion"))
        if nom_religion:
            cle = normaliser(nom_religion)
            if cle not in religions:
                religions[cle] = Religion.objects.create(nom=nom_religion)
            valeurs["religion"] = religions[cle]
        if service is not None:
            valeurs["service"] = service

        if fiche is None:
            fiche = PersonnelPermanent(
                matricule=matricule, **{k: v for k, v in valeurs.items() if v not in (None, "")}
            )
            try:
                fiche.full_clean()
            except ValidationError as erreur:
                refuser(numero, f"{matricule} : " + " ".join(erreur.messages))
                continue
            fiche.save()
            resultat["crees"] += 1
        else:
            modifie = False
            for champ, valeur in valeurs.items():
                if valeur not in (None, "") and getattr(fiche, champ) != valeur:
                    setattr(fiche, champ, valeur)
                    modifie = True
            if modifie:
                try:
                    fiche.full_clean()
                except ValidationError as erreur:
                    refuser(numero, f"{matricule} : " + " ".join(erreur.messages))
                    continue
                fiche.save()
                resultat["modifies"] += 1
        if alertes:
            resultat["erreurs"].append(f"ligne {numero} : {matricule} : " + " ; ".join(alertes))
    return resultat