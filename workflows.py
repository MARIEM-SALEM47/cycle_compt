"""Workflows : modèles par rôle, tâches à délai relatif et progression.

Aucune base de données : les modèles publiés sont dans workflows.json,
et les tâches de chaque compte dans taches.json.
"""
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

FICHIER_WORKFLOWS = Path("workflows.json")
FICHIER_TACHES = Path("taches.json")

RESPONSABLES = ["RH", "IT", "Manager", "Buddy"]
TYPES = {
    "tache": "Tâche",
    "approbation": "Approbation",
    "formation": "Formation",
    "reunion": "Réunion",
    "formulaire": "Formulaire",
}

# Le délai est en jours par rapport à la date d'arrivée (négatif = avant l'arrivée).
MODELES_PAR_DEFAUT = {
    "developpeur": {
        "libelle": "Développeur",
        "taches": [
            {"titre": "Envoyer l'e-mail de bienvenue et le guide", "responsable": "RH", "type": "tache", "decalage": -3},
            {"titre": "Préparer le poste et les accès", "responsable": "IT", "type": "tache", "decalage": -2},
            {"titre": "Créer les comptes Slack et Google", "responsable": "IT", "type": "tache", "decalage": 0},
            {"titre": "Café de bienvenue avec le buddy", "responsable": "Buddy", "type": "reunion", "decalage": 0},
            {"titre": "Réunion d'attentes avec le manager", "responsable": "Manager", "type": "reunion", "decalage": 2},
            {"titre": "Formation sécurité", "responsable": "IT", "type": "formation", "decalage": 5},
        ],
    },
    "commercial": {
        "libelle": "Commercial",
        "taches": [
            {"titre": "Envoyer le guide commercial", "responsable": "RH", "type": "tache", "decalage": -3},
            {"titre": "Valider le budget de déplacement", "responsable": "Manager", "type": "approbation", "decalage": -1},
            {"titre": "Accès au CRM", "responsable": "IT", "type": "tache", "decalage": 0},
            {"titre": "Présentation de l'offre", "responsable": "Manager", "type": "reunion", "decalage": 3},
            {"titre": "Formation produit", "responsable": "Buddy", "type": "formation", "decalage": 7},
        ],
    },
}


# ---------- Lecture et écriture JSON ----------

def _lire(chemin: Path, defaut):
    if not chemin.exists():
        return defaut
    return json.loads(chemin.read_text(encoding="utf-8"))


def _ecrire(chemin: Path, donnees) -> None:
    """Écriture atomique : le fichier n'est remplacé qu'une fois complètement écrit."""
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, chemin)


# ---------- Modèles ----------

def valider_modele(taches_brutes: list[dict]) -> list[dict]:
    """Nettoie un modèle et contrôle chaque ligne. Lève ValueError si une ligne est incorrecte."""
    propres = []
    for i, t in enumerate(taches_brutes, start=1):
        titre = str(t.get("titre", "")).strip()
        if not titre:
            continue  # ligne vide : ignorée
        if t.get("responsable") not in RESPONSABLES:
            raise ValueError(f"Ligne {i} : responsable inconnu.")
        if t.get("type") not in TYPES:
            raise ValueError(f"Ligne {i} : type de tâche inconnu.")
        try:
            decalage = int(t.get("decalage", 0))
        except (TypeError, ValueError):
            raise ValueError(f"Ligne {i} : délai invalide.")
        if not -365 <= decalage <= 365:
            raise ValueError(f"Ligne {i} : délai hors limites (de -365 à 365 jours).")
        propres.append({
            "titre": titre,
            "responsable": t["responsable"],
            "type": t["type"],
            "decalage": decalage,
        })
    if not propres:
        raise ValueError("Le modèle doit contenir au moins une tâche.")
    return sorted(propres, key=lambda x: x["decalage"])


def modeles(chemin: Path = FICHIER_WORKFLOWS) -> dict:
    """Tous les rôles : les modèles publiés remplacent les modèles par défaut."""
    publies = _lire(chemin, {})
    resultat = {}
    for role, defaut in MODELES_PAR_DEFAUT.items():
        resultat[role] = {
            "libelle": defaut["libelle"],
            "taches": publies.get(role, defaut["taches"]),
        }
    return resultat


def taches_du_role(role: str, chemin: Path = FICHIER_WORKFLOWS) -> list[dict]:
    if role not in MODELES_PAR_DEFAUT:
        raise ValueError("Rôle inconnu.")
    return modeles(chemin)[role]["taches"]


def publier(role: str, taches_brutes: list[dict], chemin: Path = FICHIER_WORKFLOWS) -> list[dict]:
    if role not in MODELES_PAR_DEFAUT:
        raise ValueError("Rôle inconnu.")
    propres = valider_modele(taches_brutes)
    publies = _lire(chemin, {})
    publies[role] = propres
    _ecrire(chemin, publies)
    return propres


# ---------- Tâches d'un compte ----------

def _date(arrivee) -> date:
    return arrivee.date() if isinstance(arrivee, datetime) else arrivee


def instancier(role: str, arrivee, chemin: Path = FICHIER_WORKFLOWS) -> list[dict]:
    """Calcule les échéances réelles à partir de la date d'arrivée."""
    jour = _date(arrivee)
    return [
        {
            "titre": t["titre"],
            "responsable": t["responsable"],
            "type": t["type"],
            "decalage": t["decalage"],
            "echeance": (jour + timedelta(days=t["decalage"])).isoformat(),
            "faite": False,
        }
        for t in taches_du_role(role, chemin)
    ]


def progression(taches: list[dict]) -> int:
    """Pourcentage de tâches faites, arrondi à l'entier."""
    if not taches:
        return 0
    return round(100 * sum(1 for t in taches if t["faite"]) / len(taches))


def en_retard(taches: list[dict], aujourdhui: date) -> int:
    return sum(
        1 for t in taches
        if not t["faite"] and date.fromisoformat(t["echeance"]) < aujourdhui
    )


def assigner(email: str, role: str, arrivee, chemin: Path = FICHIER_TACHES,
             modeles_chemin: Path = FICHIER_WORKFLOWS) -> None:
    donnees = _lire(chemin, {})
    donnees[email] = {"role": role, "taches": instancier(role, arrivee, modeles_chemin)}
    _ecrire(chemin, donnees)


def taches_de(email: str, chemin: Path = FICHIER_TACHES):
    """Renvoie {"role", "taches"} ou None si le compte n'a pas de workflow."""
    return _lire(chemin, {}).get(email)


def cocher(email: str, index: int, faite: bool, chemin: Path = FICHIER_TACHES) -> None:
    donnees = _lire(chemin, {})
    if email not in donnees:
        raise ValueError("Aucun workflow pour ce compte.")
    liste = donnees[email]["taches"]
    if not 0 <= index < len(liste):
        raise ValueError("Tâche introuvable.")
    liste[index]["faite"] = bool(faite)
    _ecrire(chemin, donnees)
