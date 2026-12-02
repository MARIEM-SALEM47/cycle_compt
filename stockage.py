"""Persistance dans un fichier JSON (sans base de données)."""
import json
import os
from datetime import datetime
from pathlib import Path

from cycle_compte import Compte, Etat

FICHIER_PAR_DEFAUT = Path("comptes.json")


def compte_vers_dict(c: Compte) -> dict:
    return {
        "email": c.email,
        "manager_email": c.manager_email,
        "etat": c.etat.value,
        "fin_suivi": c.fin_suivi.isoformat() if c.fin_suivi else None,
        "relances_envoyees": sorted(c.relances_envoyees),
        "journal": c.journal,
        "notifications": c.notifications,
        "date_creation": c.date_creation.isoformat(),
        "materiel": c.materiel,
    }


def compte_depuis_dict(d: dict) -> Compte:
    c = Compte(d["email"], d["manager_email"])
    c.etat = Etat(d["etat"])
    c.fin_suivi = datetime.fromisoformat(d["fin_suivi"]) if d["fin_suivi"] else None
    c.relances_envoyees = set(d["relances_envoyees"])
    c.journal = list(d["journal"])
    # Les champs suivants sont absents des anciens fichiers : valeurs par défaut
    c.notifications = list(d.get("notifications", []))
    c.date_creation = datetime.fromisoformat(d["date_creation"]) if d.get("date_creation") else datetime.now()
    c.materiel = d.get("materiel", "en attente")
    return c


def charger(chemin: Path = FICHIER_PAR_DEFAUT) -> list[Compte]:
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8") as f:
        return [compte_depuis_dict(d) for d in json.load(f)]


def sauvegarder(comptes: list[Compte], chemin: Path = FICHIER_PAR_DEFAUT) -> None:
    """Écriture sécurisée : fichier temporaire, puis remplacement de l'original."""
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump([compte_vers_dict(c) for c in comptes], f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, chemin)