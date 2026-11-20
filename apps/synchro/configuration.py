# Requête exécutée sur la base source de Valdafrique (lecture seule).
# Elle doit renvoyer EXACTEMENT ces colonnes ; renommez-les avec AS si besoin :
#   matricule, nom, prenom, email, fonction, service, actif
REQUETE_PERSONNEL_PERMANENT = """
    SELECT matricule, nom, prenom, email, fonction, service, actif
    FROM employes
"""

# Correspondance entre les codes de service de la base source (EN MAJUSCULES)
# et les codes de la plateforme : DG, COM, DU, RH, PROD, AQ, CQ, LABO, MAINT, MAG, INFO, ACHAT, COMPTA.
CORRESPONDANCE_SERVICES = {
    # "PRODUCTION": "PROD",
    # "MAGASIN": "MAG",
}