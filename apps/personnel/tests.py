from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.outils_tests import (
    BACKEND, Role, creer_responsable, creer_services, creer_stagiaire, creer_utilisateur,
)
from apps.contrats.models import ContratJournalier

from .forms import AgentExterneForm
from .models import AgentExterne, Stagiaire, calculer_fin_stage
from .services import renouveler_stage
from unittest.mock import patch, date, TestCase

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