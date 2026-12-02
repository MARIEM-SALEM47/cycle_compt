"""Tests des workflows : modèles, échéances relatives, progression et cochage."""
import tempfile
import unittest
from datetime import date
from pathlib import Path

import workflows as wf


class Base(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        d = Path(self.dossier.name)
        self.modeles = d / "workflows.json"
        self.taches = d / "taches.json"

    def tearDown(self):
        self.dossier.cleanup()


class Modeles(Base):
    def test_modeles_par_defaut(self):
        self.assertIn("developpeur", wf.modeles(self.modeles))

    def test_publier_remplace_le_modele(self):
        wf.publier("commercial", [
            {"titre": "Test", "responsable": "RH", "type": "tache", "decalage": 1},
        ], self.modeles)
        self.assertEqual(wf.taches_du_role("commercial", self.modeles)[0]["titre"], "Test")

    def test_responsable_inconnu_refuse(self):
        with self.assertRaises(ValueError):
            wf.publier("commercial", [
                {"titre": "X", "responsable": "Pirate", "type": "tache", "decalage": 0},
            ], self.modeles)

    def test_type_inconnu_refuse(self):
        with self.assertRaises(ValueError):
            wf.valider_modele([{"titre": "X", "responsable": "IT", "type": "magie", "decalage": 0}])

    def test_modele_vide_refuse(self):
        with self.assertRaises(ValueError):
            wf.valider_modele([{"titre": "   ", "responsable": "IT", "type": "tache", "decalage": 0}])

    def test_lignes_vides_ignorees(self):
        propres = wf.valider_modele([
            {"titre": "  ", "responsable": "IT", "type": "tache", "decalage": 0},
            {"titre": "A", "responsable": "IT", "type": "tache", "decalage": 0},
        ])
        self.assertEqual(len(propres), 1)

    def test_tri_par_delai(self):
        propres = wf.valider_modele([
            {"titre": "B", "responsable": "IT", "type": "tache", "decalage": 5},
            {"titre": "A", "responsable": "IT", "type": "tache", "decalage": -2},
        ])
        self.assertEqual([p["titre"] for p in propres], ["A", "B"])

    def test_role_inconnu_refuse(self):
        with self.assertRaises(ValueError):
            wf.publier("pirate", [
                {"titre": "X", "responsable": "IT", "type": "tache", "decalage": 0},
            ], self.modeles)


class Instanciation(Base):
    def test_echeances_relatives(self):
        taches = wf.instancier("developpeur", date(2026, 3, 10), self.modeles)
        self.assertEqual(taches[0]["echeance"], "2026-03-07")  # -3 jours

    def test_progression(self):
        taches = wf.instancier("developpeur", date(2026, 3, 10), self.modeles)
        self.assertEqual(wf.progression(taches), 0)
        taches[0]["faite"] = True
        self.assertEqual(wf.progression(taches), 17)  # 1 sur 6

    def test_en_retard(self):
        taches = wf.instancier("developpeur", date(2026, 3, 10), self.modeles)
        self.assertEqual(wf.en_retard(taches, date(2026, 3, 8)), 1)


class Comptes(Base):
    def test_assigner_et_cocher(self):
        wf.assigner("a@x.com", "developpeur", date(2026, 3, 10), self.taches, self.modeles)
        wf.cocher("a@x.com", 0, True, self.taches)
        donnees = wf.taches_de("a@x.com", self.taches)
        self.assertTrue(donnees["taches"][0]["faite"])
        self.assertEqual(donnees["role"], "developpeur")

    def test_cocher_sans_workflow_refuse(self):
        with self.assertRaises(ValueError):
            wf.cocher("inconnu@x.com", 0, True, self.taches)

    def test_index_hors_limite_refuse(self):
        wf.assigner("a@x.com", "developpeur", date(2026, 3, 10), self.taches, self.modeles)
        with self.assertRaises(ValueError):
            wf.cocher("a@x.com", 99, True, self.taches)

    def test_compte_sans_workflow(self):
        self.assertIsNone(wf.taches_de("nobody@x.com", self.taches))


if __name__ == "__main__":
    unittest.main()
