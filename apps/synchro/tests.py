from django.test import TestCase

from apps.accounts.outils_tests import Role, creer_services, creer_utilisateur
from apps.accounts.models import Utilisateur
from apps.personnel.models import PersonnelPermanent, Statut

from .importeurs import importer_permanents


def ligne(matricule="E001", fonction="Technicienne", service="PROD", actif=True):
    return {"matricule": matricule, "nom": "DIOP", "prenom": "Aminata",
            "email": f"{matricule.lower()}@test.sn", "fonction": fonction,
            "service": service, "actif": actif}


class ImportDuPersonnelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()

    def test_creation_puis_import_repetable(self):
        premier = importer_permanents([ligne("E001"), ligne("E002")])
        self.assertEqual(premier["crees"], 2)
        second = importer_permanents([ligne("E001"), ligne("E002")])
        self.assertEqual((second["crees"], second["modifies"]), (0, 0))

    def test_mise_a_jour(self):
        importer_permanents([ligne("E001")])
        resultat = importer_permanents([ligne("E001", fonction="Chef d'équipe")])
        self.assertEqual(resultat["modifies"], 1)
        self.assertEqual(PersonnelPermanent.objects.get(matricule="E001").fonction, "Chef d'équipe")

    def test_service_inconnu_ignore(self):
        resultat = importer_permanents([ligne("E006", service="INCONNU")])
        self.assertEqual(resultat["ignores"], 1)
        self.assertTrue(resultat["erreurs"])
        self.assertFalse(PersonnelPermanent.objects.filter(matricule="E006").exists())

    def test_le_depart_d_un_employe_bloque_son_compte(self):
        importer_permanents([ligne("E100")])
        compte = creer_utilisateur("e100@test.sn", Role.CONSULTATION, "E100")   # relié à la fiche
        importer_permanents([ligne("E100", actif=False)])
        compte.refresh_from_db()
        self.assertFalse(compte.is_active)
        self.assertEqual(PersonnelPermanent.objects.get(matricule="E100").statut, Statut.INACTIF)

    def test_une_demande_en_attente_n_est_jamais_activee(self):
        importer_permanents([ligne("E200")])
        compte = Utilisateur.objects.create_user(
            email="e200@test.sn", password="x", nom="Test", prenom="Test", matricule="E200",
            role=Role.CONSULTATION, is_active=False, en_attente=True,
        )
        importer_permanents([ligne("E200", actif=True)])
        compte.refresh_from_db()
        self.assertFalse(compte.is_active)
        self.assertTrue(compte.en_attente)