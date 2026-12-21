from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase, SimpleTestCase
from django.urls import reverse
from . import effectif
from django.utils import timezone
from apps.accounts.outils_tests import (
    BACKEND, Role, creer_responsable, creer_services, creer_stagiaire, creer_utilisateur,  creer_utilisateur
)
from apps.contrats.models import ContratJournalier

from .forms import AgentExterneForm
from .models import AgentExterne, Stagiaire, calculer_fin_stage, PersonnelPermanent, Religion
from .services import renouveler_stage
from unittest.mock import patch

class StagiaireTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")

    def test_calcul_de_la_date_de_fin(self):
        self.assertEqual(calculer_fin_stage(date(2026, 11, 5), 3), date(2027, 2, 4))
        self.assertEqual(calculer_fin_stage(date(2027, 1, 31), 1), date(2027, 2, 27))

    def test_fin_calculee_a_la_creation(self):
        stagiaire = creer_stagiaire(self.services["PROD"], self.resp_prod, "s1@test.sn")
        self.assertEqual(stagiaire.date_fin, date(2027, 2, 4))

    def test_renouvellement_du_stage(self):
        stagiaire = creer_stagiaire(self.services["PROD"], self.resp_prod, "s1@test.sn")
        renouveler_stage(stagiaire, 2, self.resp_prod, "Prolongation")
        stagiaire.refresh_from_db()
        self.assertEqual(stagiaire.date_fin, date(2027, 4, 4))
        self.assertEqual(stagiaire.nb_renouvellements, 1)
        self.assertEqual(stagiaire.renouvellements.count(), 1)

    def test_duree_de_renouvellement_invalide(self):
        stagiaire = creer_stagiaire(self.services["PROD"], self.resp_prod, "s1@test.sn")
        with self.assertRaises(ValidationError):
            renouveler_stage(stagiaire, 9, self.resp_prod)

    def donnees(self, service):
        return {"nom": "Ndiaye", "prenom": "Fatou", "email": "fatou@univ.sn", "etablissement": "UCAD",
                "service": service.pk, "duree_mois": 3, "date_debut": "2026-11-05"}

    def test_le_responsable_ajoute_un_stagiaire_dans_son_service(self):
        self.client.force_login(self.resp_prod, backend=BACKEND)
        reponse = self.client.post(reverse("personnel:stagiaire_creation"), self.donnees(self.services["PROD"]))
        self.assertEqual(reponse.status_code, 302)
        stagiaire = Stagiaire.objects.get(email="fatou@univ.sn")
        self.assertEqual(stagiaire.cree_par, self.resp_prod)

    def test_le_responsable_ne_peut_pas_choisir_un_autre_service(self):
        self.client.force_login(self.resp_prod, backend=BACKEND)
        reponse = self.client.post(reverse("personnel:stagiaire_creation"), self.donnees(self.services["INFO"]))
        self.assertEqual(reponse.status_code, 200)             # formulaire refusé
        self.assertFalse(Stagiaire.objects.filter(email="fatou@univ.sn").exists())


class AgentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")

    def test_le_formulaire_du_responsable_est_limite_a_son_service(self):
        form = AgentExterneForm(utilisateur=self.resp_prod)
        self.assertEqual([s.code for s in form.fields["service"].queryset], ["PROD"])
        self.assertTrue(form.fields["service"].disabled)
        self.assertEqual([c[0] for c in form.fields["type_agent"].choices],
                         [AgentExterne.TypeAgent.JOURNALIER])

    def test_le_formulaire_de_ladministrateur(self):
        form = AgentExterneForm(utilisateur=self.admin)
        self.assertEqual({s.code for s in form.fields["service"].queryset}, {"PROD", "MAG"})
        self.assertEqual(len(form.fields["type_agent"].choices), 2)

    def test_un_service_sans_journaliers_est_refuse(self):
        agent = AgentExterne(nom="A", prenom="B", numero_piece="X1", service=self.services["INFO"])
        with self.assertRaises(ValidationError):
            agent.full_clean()

    def test_le_responsable_cree_un_journalier_avec_son_contrat(self):
        self.client.force_login(self.resp_prod, backend=BACKEND)
        reponse = self.client.post(reverse("personnel:agent_creation"), {
            "nom": "Sow", "prenom": "Ibra", "numero_piece": "P9001",
            "type_agent": "JOURNALIER", "date_debut": "2026-11-05", "societe": "",
        })
        self.assertEqual(reponse.status_code, 302)
        agent = AgentExterne.objects.get(numero_piece="P9001")
        self.assertEqual(agent.cree_par, self.resp_prod)
        self.assertEqual(agent.service.code, "PROD")
        self.assertEqual(ContratJournalier.objects.filter(agent=agent).count(), 1)


class RenouvellementDuStageParLeResponsableTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.resp_mag = creer_responsable(cls.services["MAG"], "M003", "resp.mag@test.sn")
        cls.stagiaire = creer_stagiaire(cls.services["PROD"], cls.resp_prod, "s1@test.sn")

    def renouveler_par(self, utilisateur, duree="2"):
        self.client.force_login(utilisateur, backend=BACKEND)
        return self.client.post(
            reverse("personnel:stagiaire_renouveler", args=[self.stagiaire.pk]),
            {"duree_mois": duree, "motif": "Prolongation"},
        )

    def test_le_responsable_qui_l_a_ajoute_peut_renouveler(self):
        self.assertEqual(self.renouveler_par(self.resp_prod).status_code, 302)
        self.stagiaire.refresh_from_db()
        self.assertEqual(self.stagiaire.date_fin, date(2027, 4, 4))
        self.assertEqual(self.stagiaire.nb_renouvellements, 1)

    def test_un_autre_responsable_est_refuse(self):
        self.assertEqual(self.renouveler_par(self.resp_mag).status_code, 403)
        self.stagiaire.refresh_from_db()
        self.assertEqual(self.stagiaire.nb_renouvellements, 0)

    def test_le_rh_peut_renouveler(self):
        self.assertEqual(self.renouveler_par(self.rh).status_code, 302)
        self.stagiaire.refresh_from_db()
        self.assertEqual(self.stagiaire.nb_renouvellements, 1)

    def test_une_duree_invalide_est_refusee(self):
        self.renouveler_par(self.resp_prod, duree="9")
        self.stagiaire.refresh_from_db()
        self.assertEqual(self.stagiaire.nb_renouvellements, 0)

class ProgressionDuStageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.resp = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.stagiaire = creer_stagiaire(cls.services["PROD"], cls.resp, "s1@test.sn")   # 5 nov. 2026 → 4 fév. 2027

    def au(self, jour):
        return patch("apps.personnel.models.timezone.localdate", return_value=jour)

    def test_avant_le_debut(self):
        with self.au(date(2026, 11, 1)):
            self.assertEqual(self.stagiaire.progression, 0)
            self.assertEqual(self.stagiaire.couleur_progression, "bleu")

    def test_en_cours(self):
        with self.au(date(2026, 12, 20)):
            self.assertTrue(0 < self.stagiaire.progression < 100)
            self.assertEqual(self.stagiaire.couleur_progression, "vert")

    def test_la_semaine_de_la_fin_passe_en_orange(self):
        with self.au(date(2027, 2, 1)):
            self.assertEqual(self.stagiaire.couleur_progression, "ambre")
            self.assertEqual(self.stagiaire.texte_progression, "3 jours restants")

    def test_dernier_jour_et_stage_termine(self):
        with self.au(date(2027, 2, 4)):
            self.assertEqual(self.stagiaire.progression, 100)
            self.assertEqual(self.stagiaire.texte_progression, "Dernier jour")
        with self.au(date(2027, 2, 10)):
            self.assertEqual(self.stagiaire.progression, 100)
            self.assertEqual(self.stagiaire.couleur_progression, "gris")

ENTETES = ["N°", "Matricule", "NOMS ET PRENOMS", "DATE  NAISSANCE", "RELIGION", "AGE", "SEXE",
           "LIEU DE NAISSANCE", "SIT. FAMILLE", "NBRE ENFANTS", "POSTE", "GRADE", "DPTMT",
           "STATUT H/M", "NIVEAU", "DATE D'ENTRÉE", "FIN EXO", "PRÉSENCE", "CARRIÈRE"]


def ligne_effectif(matricule="E100", noms="DIOP Aminata", religion="Musulmane", dpt="PROD", poste="Technicienne"):
    return [1, matricule, noms, date(1990, 5, 12), religion, 36, "F", "Dakar", "Mariée", 2, poste,
            "M1", dpt, "M", "BTS", date(2015, 3, 2), None, "Présente", "Recrutée en 2015"]


class SeparationNomPrenomTests(SimpleTestCase):
    def test_cas_courants(self):
        self.assertEqual(effectif.separer_nom_prenom("DIOP Aminata"), ("DIOP", "Aminata"))
        self.assertEqual(effectif.separer_nom_prenom("DE LA CRUZ Maria Isabel"), ("DE LA CRUZ", "Maria Isabel"))
        self.assertEqual(effectif.separer_nom_prenom("NDIAYE AWA"), ("NDIAYE", "AWA"))
        self.assertEqual(effectif.separer_nom_prenom("Aminata"), ("Aminata", ""))

    def test_normalisation_des_en_tetes(self):
        self.assertEqual(effectif.normaliser("DATE D'ENTRÉE"), "date_d_entree")
        self.assertEqual(effectif.normaliser("STATUT H/M"), "statut_h_m")
        self.assertEqual(effectif.normaliser("N°"), "n")


class ImportEffectifTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()

    def importer(self, *lignes, **options):
        return effectif.importer(effectif.donnees_depuis_lignes([ENTETES, *lignes]), **options)

    def test_creation_complete(self):
        resultat = self.importer(ligne_effectif())
        self.assertEqual((resultat["crees"], resultat["ignores"]), (1, 0))
        fiche = PersonnelPermanent.objects.get(matricule="E100")
        self.assertEqual((fiche.nom, fiche.prenom, fiche.sexe), ("DIOP", "Aminata", "F"))
        self.assertEqual((fiche.situation_familiale, fiche.nombre_enfants), ("M", 2))
        self.assertEqual((fiche.religion.nom, fiche.service.code, fiche.type_remuneration), ("Musulmane", "PROD", "M"))
        self.assertEqual(fiche.date_entree, date(2015, 3, 2))
        self.assertEqual(fiche.fonction, "Technicienne")

    def test_import_repetable_sans_doublon(self):
        self.importer(ligne_effectif())
        resultat = self.importer(ligne_effectif())
        self.assertEqual((resultat["crees"], resultat["modifies"]), (0, 0))
        self.assertEqual(PersonnelPermanent.objects.filter(matricule="E100").count(), 1)
        self.assertEqual(Religion.objects.count(), 1)

    def test_departement_inconnu_ignore(self):
        resultat = self.importer(ligne_effectif(dpt="XYZ"))
        self.assertEqual(resultat["ignores"], 1)
        self.assertIn("XYZ", resultat["departements_inconnus"])
        self.assertFalse(PersonnelPermanent.objects.exists())

    def test_service_par_defaut_pour_les_nouvelles_fiches(self):
        self.importer(ligne_effectif(dpt="XYZ"), service_defaut="RH")
        self.assertEqual(PersonnelPermanent.objects.get(matricule="E100").service.code, "RH")

    def test_une_cellule_vide_n_efface_rien(self):
        self.importer(ligne_effectif())
        self.importer(ligne_effectif(poste="", religion=""))
        fiche = PersonnelPermanent.objects.get(matricule="E100")
        self.assertEqual(fiche.fonction, "Technicienne")
        self.assertIsNotNone(fiche.religion)


class ConfidentialiteReligionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.consultation = creer_utilisateur("consultation@test.sn", Role.CONSULTATION, "C001")
        cls.resp = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.r1 = Religion.objects.create(nom="Religionxyz")
        cls.r2 = Religion.objects.create(nom="Autrequelconque")
        cls.f1 = PersonnelPermanent.objects.create(
            nom="Fall", prenom="Awa", matricule="E1", service=cls.services["PROD"], religion=cls.r1)
        cls.f2 = PersonnelPermanent.objects.create(
            nom="Sow", prenom="Ibra", matricule="E2", service=cls.services["PROD"], religion=cls.r2)

    def html(self, utilisateur, url):
        self.client.force_login(utilisateur, backend=BACKEND)
        return self.client.get(url).content.decode()

    def test_la_religion_est_reservee_a_l_administrateur_et_au_rh(self):
        fiche = reverse("personnel:permanent_detail", args=[self.f1.pk])
        self.assertIn("Religionxyz", self.html(self.rh, fiche))
        self.assertIn("Religionxyz", self.html(self.admin, fiche))
        self.assertNotIn("Religionxyz", self.html(self.consultation, fiche))

    def test_le_filtre_par_religion_est_ignore_pour_la_consultation(self):
        url = reverse("personnel:permanent_liste") + f"?religion={self.r1.pk}&taille=100"
        lien_2 = reverse("personnel:permanent_detail", args=[self.f2.pk])
        self.assertNotIn(lien_2, self.html(self.rh, url))             # le RH voit le filtre appliqué
        self.assertIn(lien_2, self.html(self.consultation, url))      # la Consultation, non

    def test_pages_des_religions(self):
        for nom in ("personnel:religion_liste", "personnel:religion_creation"):
            for u in (self.admin, self.rh):
                self.client.force_login(u, backend=BACKEND)
                self.assertEqual(self.client.get(reverse(nom)).status_code, 200)
            for u in (self.consultation, self.resp):
                self.client.force_login(u, backend=BACKEND)
                self.assertEqual(self.client.get(reverse(nom)).status_code, 403)


class IdentiteDuCompteTests(TestCase):
    def test_la_fiche_fait_foi_pour_le_nom_du_compte(self):
        services = creer_services()
        fiche = PersonnelPermanent.objects.create(
            nom="Fall", prenom="Awa", matricule="E1", email="awa@test.sn", service=services["PROD"])
        compte = creer_utilisateur("awa@test.sn", Role.CONSULTATION, "E1")      # relié à la fiche par le matricule
        fiche.refresh_from_db()
        self.assertEqual(fiche.utilisateur, compte)
        fiche.nom = "NOUVEAU"
        fiche.save()
        compte.refresh_from_db()
        self.assertEqual(compte.nom, "NOUVEAU")



class PersonnelPermanentCarriereTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.service = cls.services["PROD"]

    def _date_pour_age(self, age):
        today = timezone.localdate()
        try:
            return date(today.year - age, today.month, today.day)
        except ValueError:
            return date(today.year - age, 2, 28)

    def test_carriere_pluriel(self):
        p = PersonnelPermanent.objects.create(
            matricule="T001",
            nom="Diop",
            prenom="Moussa",
            service=self.service,
            date_naissance=self._date_pour_age(35),
            statut="ACTIF",
        )
        self.assertEqual(p.carriere, "25 ans")
        self.assertEqual(p.statut, "ACTIF")

    def test_carriere_singulier(self):
        p = PersonnelPermanent.objects.create(
            matricule="T002",
            nom="Ndiaye",
            prenom="Awa",
            service=self.service,
            date_naissance=self._date_pour_age(59),
            statut="ACTIF",
        )
        self.assertEqual(p.carriere, "1 an")
        self.assertEqual(p.statut, "ACTIF")

    def test_retraite_a_60_ans_desactive_utilisateur(self):
        role_valide = next(iter(Role))
        user = creer_utilisateur("T003", "r@test.sn", role_valide)
        user.is_active = True
        user.save(update_fields=["is_active"])
        p = PersonnelPermanent.objects.create(
            matricule="T003",
            nom="Fall",
            prenom="Ibrahima",
            service=self.service,
            date_naissance=self._date_pour_age(60),
            statut="ACTIF",
            utilisateur=user,
        )
        user.refresh_from_db()
        self.assertEqual(p.carriere, "0 an")
        self.assertEqual(p.statut, "INACTIF")
        self.assertFalse(user.is_active)

    def test_carriere_vide_sans_date_naissance(self):
        p = PersonnelPermanent.objects.create(
            matricule="T004",
            nom="Sarr",
            prenom="Fatou",
            service=self.service,
            date_naissance=None,
            statut="ACTIF",
        )
        self.assertEqual(p.carriere, "")