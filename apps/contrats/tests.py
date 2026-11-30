from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from io import StringIO

from django.core import mail
from django.core.management import call_command
from apps.accounts.outils_tests import (
    BACKEND, Role, creer_agent, creer_responsable, creer_services, creer_utilisateur,
)
from apps.personnel.models import AgentExterne

from .services import creer_contrat, renouveler


class RegleDesQuatreJoursTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.agent = creer_agent(cls.services["PROD"], cls.rh, "P0001")
        cls.prestataire = creer_agent(
            cls.services["PROD"], cls.rh, "P0002", type_agent=AgentExterne.TypeAgent.PERMANENT
        )

    def test_contrat_de_quatre_jours_inclus(self):
        contrat = creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        self.assertEqual(contrat.date_fin, date(2026, 11, 5))
        self.assertEqual(contrat.duree_jours, 4)

    def test_renouvellement_commence_le_lendemain(self):
        contrat = creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        nouveau = renouveler(contrat, "Besoin de production", self.rh)
        self.assertEqual(nouveau.date_debut, date(2026, 11, 6))
        self.assertEqual(nouveau.date_fin, date(2026, 11, 9))
        self.assertEqual(nouveau.contrat_precedent, contrat)

    def test_un_contrat_ne_se_renouvelle_qu_une_fois(self):
        contrat = creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        renouveler(contrat, "Besoin de production", self.rh)
        with self.assertRaises(ValidationError):
            renouveler(contrat, "Encore", self.rh)

    def test_motif_obligatoire(self):
        contrat = creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        with self.assertRaises(ValidationError):
            renouveler(contrat, "", self.rh)

    def test_un_prestataire_n_a_pas_de_contrat(self):
        with self.assertRaises(ValidationError):
            creer_contrat(self.prestataire, date(2026, 11, 2), self.rh)

    def test_pas_de_chevauchement(self):
        creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        with self.assertRaises(ValidationError):
            creer_contrat(self.agent, date(2026, 11, 4), self.rh)

    def test_jours_effectues_limites_a_la_duree(self):
        contrat = creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        contrat.nb_jours_effectues = 5
        with self.assertRaises(ValidationError):
            contrat.full_clean()

    def test_statut_calcule_a_partir_des_dates(self):
        contrat = creer_contrat(self.agent, date(2026, 11, 2), self.rh)
        for jour, attendu in [(date(2026, 11, 1), "À venir"), (date(2026, 11, 4), "En cours"),
                              (date(2026, 11, 6), "Expiré")]:
            with patch("apps.contrats.models.timezone.localdate", return_value=jour):
                self.assertEqual(contrat.statut, attendu)


class SaisieDesJoursTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.resp_mag = creer_responsable(cls.services["MAG"], "M003", "resp.mag@test.sn")
        cls.agent = creer_agent(cls.services["PROD"], cls.resp_prod, "P0001")
        cls.contrat = creer_contrat(cls.agent, date(2026, 11, 2), cls.resp_prod)

    def poster(self, utilisateur, jours="2", heures="1.5"):
        self.client.force_login(utilisateur, backend=BACKEND)
        return self.client.post(
            reverse("contrats:pointage", args=[self.contrat.pk]),
            {"nb_jours_effectues": jours, "nb_heures_sup": heures},
        )

    def test_le_responsable_de_l_agent_peut_saisir(self):
        self.assertEqual(self.poster(self.resp_prod).status_code, 302)
        self.contrat.refresh_from_db()
        self.assertEqual(self.contrat.nb_jours_effectues, 2)
        self.assertEqual(self.contrat.nb_heures_sup, Decimal("1.5"))

    def test_un_autre_responsable_est_refuse(self):
        self.assertEqual(self.poster(self.resp_mag).status_code, 403)
        self.contrat.refresh_from_db()
        self.assertEqual(self.contrat.nb_jours_effectues, 0)

    def test_le_rh_peut_saisir(self):
        self.assertEqual(self.poster(self.rh).status_code, 302)
        self.contrat.refresh_from_db()
        self.assertEqual(self.contrat.nb_jours_effectues, 2)

    def test_trop_de_jours_refuse(self):
        self.poster(self.resp_prod, jours="9")
        self.contrat.refresh_from_db()
        self.assertEqual(self.contrat.nb_jours_effectues, 0)


class AlertesExpirationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.resp_mag = creer_responsable(cls.services["MAG"], "M003", "resp.mag@test.sn")
        cls.resp_info = creer_responsable(cls.services["INFO"], "M002", "resp.info@test.sn")
        agent_prod = creer_agent(cls.services["PROD"], cls.resp_prod, "P1")
        agent_mag = creer_agent(cls.services["MAG"], cls.resp_mag, "P2")
        agent_loin = creer_agent(cls.services["MAG"], cls.resp_mag, "P3")
        cls.c_prod = creer_contrat(agent_prod, date(2026, 11, 2), cls.rh)     # fin le 5 novembre
        cls.c_mag = creer_contrat(agent_mag, date(2026, 11, 2), cls.rh)       # fin le 5 novembre
        creer_contrat(agent_loin, date(2026, 11, 10), cls.rh)                 # fin le 13 novembre

    def aujourdhui(self):
        return patch("apps.contrats.models.timezone.localdate", return_value=date(2026, 11, 4))

    def test_seuls_les_contrats_proches_sont_signales(self):
        from .services import a_renouveler
        with self.aujourdhui():
            self.assertEqual({c.pk for c in a_renouveler()}, {self.c_prod.pk, self.c_mag.pk})

    def test_un_contrat_renouvele_n_est_plus_signale(self):
        from .services import a_renouveler
        with self.aujourdhui():
            renouveler(self.c_prod, "Besoin de production", self.rh)
            self.assertEqual({c.pk for c in a_renouveler()}, {self.c_mag.pk})

    def test_chacun_ne_voit_que_ses_contrats(self):
        from .services import a_renouveler_pour
        with self.aujourdhui():
            self.assertEqual({c.pk for c in a_renouveler_pour(self.rh)}, {self.c_prod.pk, self.c_mag.pk})
            self.assertEqual({c.pk for c in a_renouveler_pour(self.resp_prod)}, {self.c_prod.pk})
            self.assertEqual({c.pk for c in a_renouveler_pour(self.resp_mag)}, {self.c_mag.pk})
            self.assertEqual(a_renouveler_pour(self.resp_info).count(), 0)

    def test_la_commande_envoie_les_bons_e_mails(self):
        with self.aujourdhui():
            call_command("alertes_expiration", stdout=StringIO())
        envois = {m.to[0]: m.body for m in mail.outbox}
        self.assertEqual(set(envois), {"admin@test.sn", "rh@test.sn", "resp.prod@test.sn", "resp.mag@test.sn"})
        self.assertIn("Production", envois["resp.prod@test.sn"])
        self.assertNotIn("Magasin", envois["resp.prod@test.sn"])
        self.assertIn("Magasin", envois["resp.mag@test.sn"])
        self.assertNotIn("Production", envois["resp.mag@test.sn"])
        self.assertIn("Production", envois["rh@test.sn"])
        self.assertIn("Magasin", envois["rh@test.sn"])