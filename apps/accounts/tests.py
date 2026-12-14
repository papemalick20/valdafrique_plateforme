import re

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Utilisateur
from apps.contrats.services import creer_contrat
from apps.personnel.models import PersonnelPermanent
from apps.reporting.rapports import construire

from .outils_tests import (
    BACKEND, MOT_DE_PASSE, Role, creer_agent, creer_responsable, creer_services,
    creer_stagiaire, creer_utilisateur,
)
from datetime import date


class AccesParRoleTests(TestCase):
    """Chaque rôle n'accède qu'aux pages prévues."""

    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.consultation = creer_utilisateur("consultation@test.sn", Role.CONSULTATION, "C001")
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.resp_info = creer_responsable(cls.services["INFO"], "M002", "resp.info@test.sn")

    def code(self, utilisateur, nom_url):
        self.client.force_login(utilisateur, backend=BACKEND)
        return self.client.get(reverse(nom_url)).status_code

    def verifier(self, nom_url, autorises, interdits):
        for u in autorises:
            self.assertEqual(self.code(u, nom_url), 200, f"{u.email} devrait accéder à {nom_url}")
        for u in interdits:
            self.assertEqual(self.code(u, nom_url), 403, f"{u.email} ne devrait pas accéder à {nom_url}")

    def test_roles_attribues_automatiquement(self):
        self.assertEqual(self.resp_prod.role, Role.RESPONSABLE)
        self.assertEqual(self.resp_info.role, Role.RESPONSABLE)

    def test_peut_modifier_reserve_a_ladministrateur_et_au_rh(self):
        # Ce test aurait détecté l'élargissement accidentel de peut_modifier
        self.assertTrue(self.admin.peut_modifier)
        self.assertTrue(self.rh.peut_modifier)
        self.assertFalse(self.consultation.peut_modifier)
        self.assertFalse(self.resp_prod.peut_modifier)
        self.assertFalse(self.resp_info.peut_modifier)

    def test_personnel_permanent_ferme_aux_responsables(self):
        self.verifier("personnel:permanent_liste",
                      [self.admin, self.rh, self.consultation], [self.resp_prod, self.resp_info])
        self.verifier("personnel:permanent_creation",
                      [self.admin, self.rh], [self.consultation, self.resp_prod, self.resp_info])

    def test_agents_et_contrats_selon_les_services_du_responsable(self):
        for nom in ("personnel:agent_liste", "contrats:liste"):
            self.verifier(nom, [self.admin, self.rh, self.consultation, self.resp_prod], [self.resp_info])
        self.verifier("personnel:agent_creation",
                      [self.admin, self.rh, self.resp_prod], [self.consultation, self.resp_info])

    def test_stagiaires(self):
        self.verifier("personnel:stagiaire_liste",
                      [self.admin, self.rh, self.consultation, self.resp_prod, self.resp_info], [])
        self.verifier("personnel:stagiaire_creation",
                      [self.admin, self.rh, self.resp_prod, self.resp_info], [self.consultation])

    def test_pages_d_administration(self):
        self.verifier("audit:liste", [self.admin], [self.rh, self.consultation, self.resp_prod])
        self.verifier("synchro:liste", [self.admin], [self.rh, self.consultation, self.resp_prod])
        self.verifier("comptes_a_valider", [self.admin, self.rh], [self.consultation, self.resp_prod])
        self.verifier("reinitialisations", [self.admin, self.rh], [self.consultation, self.resp_prod])

    def test_accueil_du_responsable(self):
        self.client.force_login(self.resp_prod, backend=BACKEND)
        self.assertRedirects(self.client.get(reverse("accueil")), reverse("personnel:mon_espace"),
                             fetch_redirect_response=False)
        self.assertEqual(self.code(self.resp_prod, "reporting:tableau_de_bord"), 302)
        self.assertEqual(self.code(self.resp_prod, "personnel:mon_espace"), 200)
        self.assertEqual(self.code(self.admin, "reporting:tableau_de_bord"), 200)


    def test_profil_accessible_a_tous_les_roles(self):
        for u in (self.admin, self.rh, self.consultation, self.resp_prod, self.resp_info):
            self.assertEqual(self.code(u, "profil"), 200, u.email)


    def test_profil_demande_une_connexion(self):
        self.client.logout()
        reponse = self.client.get(reverse("profil"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("connexion"), reponse.url)


class VisibiliteTests(TestCase):
    """Un responsable ne voit que ce qu'il a lui-même ajouté ; l'Administrateur et le RH voient tout."""

    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.consultation = creer_utilisateur("consultation@test.sn", Role.CONSULTATION, "C001")
        cls.resp_prod = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        cls.resp_mag = creer_responsable(cls.services["MAG"], "M003", "resp.mag@test.sn")
        cls.resp_info = creer_responsable(cls.services["INFO"], "M002", "resp.info@test.sn")
        cls.agent = creer_agent(cls.services["PROD"], cls.resp_prod, "P0001")
        cls.contrat = creer_contrat(cls.agent, date(2026, 11, 2), cls.resp_prod)
        cls.stagiaire = creer_stagiaire(cls.services["PROD"], cls.resp_prod, "stagiaire@test.sn")

    def liste_contient(self, utilisateur, nom_liste, lien):
        self.client.force_login(utilisateur, backend=BACKEND)
        html = self.client.get(reverse(nom_liste) + "?taille=100").content.decode()
        return lien in html

    def code(self, utilisateur, url):
        self.client.force_login(utilisateur, backend=BACKEND)
        return self.client.get(url).status_code

    def test_agents(self):
        lien = reverse("personnel:agent_detail", args=[self.agent.pk])
        for u in (self.resp_prod, self.admin, self.rh):
            self.assertTrue(self.liste_contient(u, "personnel:agent_liste", lien), u.email)
            self.assertEqual(self.code(u, lien), 200)
        self.assertFalse(self.liste_contient(self.resp_mag, "personnel:agent_liste", lien))
        self.assertEqual(self.code(self.resp_mag, lien), 404)

    def test_contrats(self):
        lien = reverse("personnel:agent_detail", args=[self.agent.pk])
        for u in (self.resp_prod, self.admin, self.rh):
            self.assertTrue(self.liste_contient(u, "contrats:liste", lien), u.email)
        self.assertFalse(self.liste_contient(self.resp_mag, "contrats:liste", lien))

    def test_stagiaires(self):
        lien = reverse("personnel:stagiaire_detail", args=[self.stagiaire.pk])
        for u in (self.resp_prod, self.admin, self.rh, self.consultation):
            self.assertTrue(self.liste_contient(u, "personnel:stagiaire_liste", lien), u.email)
            self.assertEqual(self.code(u, lien), 200)
        for u in (self.resp_mag, self.resp_info):
            self.assertFalse(self.liste_contient(u, "personnel:stagiaire_liste", lien), u.email)
            self.assertEqual(self.code(u, lien), 404)

    def test_rapports(self):
        self.assertEqual(construire("stagiaires", utilisateur=self.resp_prod).count(), 1)
        self.assertEqual(construire("stagiaires", utilisateur=self.resp_info).count(), 0)
        self.assertEqual(construire("stagiaires", utilisateur=self.admin).count(), 1)
        self.assertEqual(construire("journaliers", utilisateur=self.resp_prod).count(), 1)
        self.assertEqual(construire("journaliers", utilisateur=self.resp_mag).count(), 0)
        self.assertEqual(construire("journaliers", utilisateur=self.rh).count(), 1)
        self.assertEqual(construire("permanents", utilisateur=self.resp_prod).count(), 0)
        self.assertGreater(construire("permanents", utilisateur=self.admin).count(), 0)


class CreationDeCompteTests(TestCase):
    """Fiche créée par l'administration, puis compte créé par la personne et validé."""

    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.fiche = PersonnelPermanent.objects.create(
            nom="Fall", prenom="Awa", matricule="E100", email="awa@test.sn",
            fonction="Technicienne", service=cls.services["PROD"],
        )

    DONNEES = {"nom": "Fall", "prenom": "Awa", "email": "awa@test.sn",
               "password1": MOT_DE_PASSE, "password2": MOT_DE_PASSE}

    def demander(self, **changements):
        return self.client.post(reverse("inscription"), {**self.DONNEES, **changements})

    def connexion(self, identifiant):
        self.client.logout()
        return self.client.post(reverse("connexion"), {"username": identifiant, "password": MOT_DE_PASSE})

    def test_la_demande_reste_en_attente(self):
        self.demander()
        compte = Utilisateur.objects.get(email="awa@test.sn")
        self.assertTrue(compte.en_attente)
        self.assertFalse(compte.is_active)
        self.assertEqual(compte.matricule, "E100")          # attribué par l'administration

    def test_email_inconnu_ne_cree_rien(self):
        avant = Utilisateur.objects.count()
        self.demander(email="inconnu@test.sn")
        self.assertEqual(Utilisateur.objects.count(), avant)

    def test_connexion_refusee_avant_validation(self):
        self.demander()
        self.connexion("E100")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_validation_envoie_le_matricule(self):
        self.demander()
        compte = Utilisateur.objects.get(email="awa@test.sn")
        self.client.force_login(self.admin, backend=BACKEND)
        self.client.post(reverse("valider_compte", args=[compte.pk]))
        compte.refresh_from_db()
        self.assertTrue(compte.is_active)
        self.assertFalse(compte.en_attente)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["awa@test.sn"])
        self.assertIn("E100", mail.outbox[0].body)
        self.connexion("E100")
        self.assertIn("_auth_user_id", self.client.session)

    def test_refus_conserve_la_fiche(self):
        self.demander()
        compte = Utilisateur.objects.get(email="awa@test.sn")
        self.client.force_login(self.admin, backend=BACKEND)
        self.client.post(reverse("refuser_compte", args=[compte.pk]))
        self.assertFalse(Utilisateur.objects.filter(email="awa@test.sn").exists())
        self.assertTrue(PersonnelPermanent.objects.filter(matricule="E100").exists())

    def test_un_compte_en_attente_ne_se_connecte_pas_meme_s_il_est_actif(self):
        self.demander()
        Utilisateur.objects.filter(email="awa@test.sn").update(is_active=True)   # cas anormal
        self.connexion("E100")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_le_nom_saisi_reste_visible_jusqu_a_la_validation(self):
        self.demander(nom="Fal")                         # faute de frappe volontaire
        self.assertEqual(Utilisateur.objects.get(email="awa@test.sn").nom, "Fal")


class ReinitialisationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.rh = creer_utilisateur("rh@test.sn", Role.AGENT_RH, "R001")
        cls.consultation = creer_utilisateur("consultation@test.sn", Role.CONSULTATION, "C001")

    def test_le_rh_ne_reinitialise_pas_ladministrateur(self):
        self.client.force_login(self.rh, backend=BACKEND)
        reponse = self.client.post(reverse("reinitialiser_compte", args=[self.admin.pk]))
        self.assertEqual(reponse.status_code, 403)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(MOT_DE_PASSE))

    def test_pas_de_reinitialisation_de_son_propre_compte(self):
        self.client.force_login(self.admin, backend=BACKEND)
        self.client.post(reverse("reinitialiser_compte", args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password(MOT_DE_PASSE))

    def test_mot_de_passe_temporaire_a_changer(self):
        self.client.force_login(self.admin, backend=BACKEND)
        self.client.post(reverse("reinitialiser_compte", args=[self.consultation.pk]))
        self.consultation.refresh_from_db()
        self.assertTrue(self.consultation.doit_changer_mot_de_passe)
        temporaire = re.search(r"mot de passe temporaire : (\S+)", mail.outbox[0].body).group(1)

        self.client.logout()
        self.client.post(reverse("connexion"), {"username": "C001", "password": temporaire})
        self.assertIn("_auth_user_id", self.client.session)
        # Tant que le mot de passe n'est pas changé, tout renvoie vers la page de changement
        reponse = self.client.get(reverse("reporting:tableau_de_bord"))
        self.assertRedirects(reponse, reverse("changer_mot_de_passe"), fetch_redirect_response=False)

    def test_la_demande_apparait_chez_l_administrateur(self):
        self.client.post(reverse("mot_de_passe_oublie"), {"identifiant": "C001"})
        self.consultation.refresh_from_db()
        self.assertIsNotNone(self.consultation.reinitialisation_demandee)
        self.client.force_login(self.admin, backend=BACKEND)
        self.assertIn(self.consultation.email, self.client.get(reverse("reinitialisations")).content.decode())

    def test_le_mot_de_passe_temporaire_s_affiche_a_l_ecran(self):
        self.client.force_login(self.admin, backend=BACKEND)
        reponse = self.client.post(reverse("reinitialiser_compte", args=[self.consultation.pk]), follow=True)
        self.assertIn("Mot de passe temporaire", reponse.content.decode())

class NotificationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.services = creer_services()
        cls.admin = creer_utilisateur("admin@test.sn", Role.ADMINISTRATEUR, "A001")
        cls.resp = creer_responsable(cls.services["PROD"], "M001", "resp.prod@test.sn")
        Utilisateur.objects.create_user(
            email="attente@test.sn", password="x", nom="Test", prenom="Attente", matricule="E900",
            role=Role.CONSULTATION, is_active=False, en_attente=True,
        )

    def contexte(self, utilisateur):
        self.client.force_login(utilisateur, backend=BACKEND)
        return self.client.get(reverse("profil")).context

    def test_l_administrateur_voit_les_demandes_de_compte(self):
        contexte = self.contexte(self.admin)
        self.assertEqual(contexte["nb_comptes_en_attente"], 1)
        self.assertGreaterEqual(contexte["nb_notifications"], 1)
        self.assertTrue(any("compte" in n["texte"] for n in contexte["notifications"]))

    def test_le_responsable_ne_voit_pas_les_demandes_de_compte(self):
        contexte = self.contexte(self.resp)
        self.assertNotIn("nb_comptes_en_attente", contexte)
        self.assertFalse(any("compte" in n["texte"] for n in contexte["notifications"]))

