from datetime import date

from apps.accounts.models import Utilisateur
from apps.organisation.models import Service
from apps.personnel.models import AgentExterne, PersonnelPermanent, Stagiaire

BACKEND = "apps.accounts.backends.IdentifiantBackend"
MOT_DE_PASSE = "Motdepasse2026!"
Role = Utilisateur.Role


def creer_services():
    donnees = [
        ("PROD", "Production", True),
        ("MAG", "Magasin", True),
        ("INFO", "Informatique", False),
        ("RH", "Ressources humaines", False),
    ]
    return {
        code: Service.objects.create(code=code, nom=nom, accepte_journaliers=accepte)
        for code, nom, accepte in donnees
    }


def creer_utilisateur(email, role, matricule):
    return Utilisateur.objects.create_user(
        email=email, password=MOT_DE_PASSE, nom=email.split("@")[0].upper(),
        prenom="Test", matricule=matricule, role=role,
    )


def creer_responsable(service, matricule, email):
    """Fiche de personnel permanent + compte, désigné responsable du service.
    Le rôle « Responsable de service » est attribué automatiquement."""
    fiche = PersonnelPermanent.objects.create(
        nom=email.split("@")[0].upper(), prenom="Resp", matricule=matricule,
        email=email, fonction="Responsable", service=service,
    )
    utilisateur = creer_utilisateur(email, Role.CONSULTATION, matricule)
    service.responsable = fiche
    service.save()
    utilisateur.refresh_from_db()
    return utilisateur


def creer_agent(service, auteur, numero_piece, type_agent=AgentExterne.TypeAgent.JOURNALIER):
    return AgentExterne.objects.create(
        nom="AGENT", prenom="Test", numero_piece=numero_piece, service=service,
        type_agent=type_agent, cree_par=auteur,
    )


def creer_stagiaire(service, auteur, email, debut=date(2026, 11, 5), duree=3):
    return Stagiaire.objects.create(
        nom="STAGIAIRE", prenom="Test", email=email, etablissement="UCAD",
        service=service, duree_mois=duree, date_debut=debut, cree_par=auteur,
    )