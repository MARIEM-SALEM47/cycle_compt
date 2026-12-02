import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

import cycle_compte as cc
from cycle_compte import (
    Compte, Etat, creer_compte, materiel_recu,
    demander_depart, verifier_relances_et_fermetures,
)

EMAIL = "ali@entreprise.com"
MANAGER = "manager@entreprise.com"


class Base(unittest.TestCase):
    def setUp(self):
        # Évite d'afficher les messages pendant les tests
        patcher = patch.object(cc, "notifier")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.c = Compte(EMAIL, MANAGER)

    def destinataires(self, c=None):
        c = c or self.c
        return [n["destinataire"] for n in c.notifications]


# ---------- Arrivée ----------

class CasArrivee(Base):
    def test_materiel_disponible_envoie_le_recapitulatif(self):
        creer_compte(self.c, materiel_disponible=True)
        self.assertEqual(self.c.etat, Etat.ACTIF)
        self.assertEqual(self.destinataires(), [MANAGER])
        self.assertTrue(self.c.notifications[0]["sujet"].startswith("Récapitulatif"))

    def test_materiel_absent_previent_it_sans_recapitulatif(self):
        creer_compte(self.c, materiel_disponible=False)
        self.assertEqual(self.c.etat, Etat.EN_ATTENTE_MATERIEL)
        self.assertEqual(self.destinataires(), [cc.IT])
        self.assertNotIn(MANAGER, self.destinataires())

    def test_materiel_recu_envoie_le_recapitulatif_apres_validation(self):
        creer_compte(self.c, materiel_disponible=False)
        materiel_recu(self.c)
        self.assertEqual(self.c.etat, Etat.ACTIF)
        self.assertEqual(self.c.materiel, "reçu")
        self.assertEqual(self.destinataires(), [cc.IT, MANAGER])

    def test_materiel_recu_sans_attente_est_refuse(self):
        with self.assertRaises(ValueError):
            materiel_recu(self.c)

    def test_creer_compte_deux_fois_est_refuse(self):
        creer_compte(self.c, materiel_disponible=True)
        with self.assertRaises(ValueError):
            creer_compte(self.c, materiel_disponible=True)


# ---------- Départ ----------

class CasDepart(Base):
    def setUp(self):
        super().setUp()
        creer_compte(self.c, materiel_disponible=True)

    def test_depart_depuis_actif_lance_le_suivi(self):
        demander_depart(self.c, jours_suivi=7)
        self.assertEqual(self.c.etat, Etat.BOITE_SUIVIE)
        duree = self.c.fin_suivi - datetime.now()
        self.assertGreater(duree, timedelta(days=6, hours=23))
        self.assertLessEqual(duree, timedelta(days=7))

    def test_depart_depuis_attente_materiel_est_refuse(self):
        c2 = Compte("b@entreprise.com", MANAGER)
        creer_compte(c2, materiel_disponible=False)
        with self.assertRaises(ValueError):
            demander_depart(c2)

    def test_depart_sur_compte_ferme_est_refuse(self):
        demander_depart(self.c)
        verifier_relances_et_fermetures([self.c], maintenant=self.c.fin_suivi + timedelta(minutes=1))
        with self.assertRaises(ValueError):
            demander_depart(self.c)


# ---------- Relances et fermeture ----------

class CasRelances(Base):
    def setUp(self):
        super().setUp()
        creer_compte(self.c, materiel_disponible=True)
        demander_depart(self.c, jours_suivi=7)
        self.fin = self.c.fin_suivi
        self.c.notifications.clear()  # on ne compte que les messages des relances

    def test_pas_de_relance_loin_de_la_fin(self):
        bilan = verifier_relances_et_fermetures([self.c], maintenant=self.fin - timedelta(days=5))
        self.assertEqual(bilan, {"relances": 0, "fermetures": 0})
        self.assertEqual(self.c.notifications, [])

    def test_relance_a_2_jours_previent_it_et_manager(self):
        bilan = verifier_relances_et_fermetures([self.c], maintenant=self.fin - timedelta(days=2))
        self.assertEqual(bilan, {"relances": 1, "fermetures": 0})
        self.assertEqual(self.destinataires(), [cc.IT, MANAGER])
        self.assertEqual(self.c.relances_envoyees, {2})

    def test_pas_de_relance_en_double(self):
        verifier_relances_et_fermetures([self.c], maintenant=self.fin - timedelta(days=2))
        bilan = verifier_relances_et_fermetures([self.c], maintenant=self.fin - timedelta(days=1))
        self.assertEqual(bilan["relances"], 0)

    def test_fermeture_apres_la_fin_du_suivi(self):
        bilan = verifier_relances_et_fermetures([self.c], maintenant=self.fin + timedelta(minutes=1))
        self.assertEqual(self.c.etat, Etat.FERME)
        # La relance part aussi le jour de la fermeture, puis le compte est fermé
        self.assertEqual(bilan, {"relances": 1, "fermetures": 1})
        self.assertTrue(self.c.notifications[-1]["sujet"].startswith("Compte fermé"))

    def test_compte_non_suivi_est_ignore(self):
        actif = Compte("c@entreprise.com", MANAGER)
        creer_compte(actif, materiel_disponible=True)
        bilan = verifier_relances_et_fermetures([actif], maintenant=self.fin + timedelta(days=100))
        self.assertEqual(bilan, {"relances": 0, "fermetures": 0})
        self.assertEqual(actif.etat, Etat.ACTIF)

    def test_plusieurs_comptes_traites_dans_une_passe(self):
        c2 = Compte("d@entreprise.com", MANAGER)
        creer_compte(c2, materiel_disponible=True)
        demander_depart(c2, jours_suivi=7)
        bilan = verifier_relances_et_fermetures([self.c, c2], maintenant=self.fin + timedelta(minutes=1))
        self.assertEqual(bilan, {"relances": 2, "fermetures": 2})


# ---------- Transitions et journal ----------

class CasTransitions(Base):
    def test_saut_d_etape_est_interdit(self):
        creer_compte(self.c, materiel_disponible=True)
        with self.assertRaises(ValueError):
            self.c.changer_etat(Etat.FERME, "IT")

    def test_etat_ferme_est_definitif(self):
        creer_compte(self.c, materiel_disponible=True)
        demander_depart(self.c)
        verifier_relances_et_fermetures([self.c], maintenant=self.c.fin_suivi + timedelta(minutes=1))
        with self.assertRaises(ValueError):
            self.c.changer_etat(Etat.ACTIF, "IT")

    def test_journal_trace_les_etapes_dans_l_ordre(self):
        creer_compte(self.c, materiel_disponible=False)
        materiel_recu(self.c)
        demander_depart(self.c)
        verifier_relances_et_fermetures([self.c], maintenant=self.c.fin_suivi + timedelta(minutes=1))
        attendu = [
            "IT: demande_creee -> en_attente_materiel",
            "IT: en_attente_materiel -> compte_cree",
            "système: compte_cree -> actif",
            "RH: actif -> depart_demande",
            "IT: depart_demande -> boite_suivie",
            "système: boite_suivie -> ferme",
        ]
        positions = [
            next(i for i, ligne in enumerate(self.c.journal) if etape in ligne)
            for etape in attendu
        ]
        self.assertEqual(positions, sorted(positions))


if __name__ == "__main__":
    unittest.main()