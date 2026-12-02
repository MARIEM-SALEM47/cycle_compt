import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from cycle_compte import Compte, Etat, creer_compte, demander_depart, verifier_relances_et_fermetures
from stockage import charger, sauvegarder

DOSSIER = Path(__file__).parent


class Persistance(unittest.TestCase):
    def test_aller_retour_conserve_tout(self):
        with tempfile.TemporaryDirectory() as tmp:
            chemin = Path(tmp) / "comptes.json"
            c = Compte("ali@entreprise.com", "manager@entreprise.com")
            creer_compte(c, materiel_disponible=True)
            demander_depart(c, jours_suivi=30)
            verifier_relances_et_fermetures([c], maintenant=c.fin_suivi - timedelta(days=2))

            sauvegarder([c], chemin)
            relu = charger(chemin)[0]

            self.assertEqual(relu.email, c.email)
            self.assertEqual(relu.etat, Etat.BOITE_SUIVIE)
            self.assertEqual(relu.fin_suivi, c.fin_suivi)
            self.assertEqual(relu.relances_envoyees, {2})
            self.assertEqual(relu.journal, c.journal)

    def test_fichier_absent_donne_liste_vide(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(charger(Path(tmp) / "absent.json"), [])

    def test_cli_arrivee_puis_depart(self):
        with tempfile.TemporaryDirectory() as tmp:
            fichier = str(Path(tmp) / "comptes.json")
            base = [sys.executable, str(DOSSIER / "cli.py"), "--fichier", fichier]
            email = "ali@entreprise.com"

            r = subprocess.run(base + ["arrivee", email, "manager@entreprise.com", "--materiel"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

            r = subprocess.run(base + ["depart", email], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

            r = subprocess.run(base + ["liste"], capture_output=True, text=True)
            self.assertIn("boite_suivie", r.stdout)

    def test_cli_refuse_un_doublon(self):
        with tempfile.TemporaryDirectory() as tmp:
            fichier = str(Path(tmp) / "comptes.json")
            base = [sys.executable, str(DOSSIER / "cli.py"), "--fichier", fichier]
            args = base + ["arrivee", "ali@entreprise.com", "manager@entreprise.com"]
            subprocess.run(args, capture_output=True, text=True)
            r = subprocess.run(args, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("déjà existant", r.stderr)


if __name__ == "__main__":
    unittest.main()