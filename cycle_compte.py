"""
Cycle de vie d'un compte utilisateur (arrivée -> départ).
Python 3.10+ ; aucune dépendance externe.
"""
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

IT = "it@entreprise.com"
SEUIL_RELANCE_JOURS = 2   # relance quand il reste 2 jours ou moins
CLE_RELANCE = 2           # identifiant de cette relance dans relances_envoyees


class Etat(Enum):
    DEMANDE_CREEE = "demande_creee"
    EN_ATTENTE_MATERIEL = "en_attente_materiel"
    COMPTE_CREE = "compte_cree"
    ACTIF = "actif"
    DEPART_DEMANDE = "depart_demande"
    BOITE_SUIVIE = "boite_suivie"
    FERME = "ferme"


# Transitions autorisées : impossible de sauter une étape
TRANSITIONS = {
    Etat.DEMANDE_CREEE: {Etat.EN_ATTENTE_MATERIEL, Etat.COMPTE_CREE},
    Etat.EN_ATTENTE_MATERIEL: {Etat.COMPTE_CREE},
    Etat.COMPTE_CREE: {Etat.ACTIF},
    Etat.ACTIF: {Etat.DEPART_DEMANDE},
    Etat.DEPART_DEMANDE: {Etat.BOITE_SUIVIE},
    Etat.BOITE_SUIVIE: {Etat.FERME},
    Etat.FERME: set(),
}


@dataclass
class Compte:
    email: str
    manager_email: str
    etat: Etat = Etat.DEMANDE_CREEE
    fin_suivi: datetime | None = None
    relances_envoyees: set[int] = field(default_factory=set)
    journal: list[str] = field(default_factory=list)
    notifications: list[dict] = field(default_factory=list)
    date_creation: datetime = field(default_factory=datetime.now)
    materiel: str = "en attente"  # "en attente", "disponible" ou "reçu"

    def changer_etat(self, nouvel_etat: Etat, acteur: str, detail: str = "") -> None:
        if nouvel_etat not in TRANSITIONS[self.etat]:
            raise ValueError(f"Transition interdite : {self.etat.value} -> {nouvel_etat.value}")
        horodatage = datetime.now().isoformat(timespec="seconds")
        self.journal.append(
            f"[{horodatage}] {acteur}: {self.etat.value} -> {nouvel_etat.value} {detail}".strip()
        )
        self.etat = nouvel_etat

    def journaliser(self, acteur: str, texte: str) -> None:
        """Ajoute une entrée au journal sans changer l'état du compte."""
        horodatage = datetime.now().isoformat(timespec="seconds")
        self.journal.append(f"[{horodatage}] {acteur}: {texte}")

    def envoyer(self, destinataire: str, role: str, sujet: str, contenu: str) -> None:
        """Simule l'envoi d'un e-mail : trace le message et l'ajoute à l'historique."""
        self.notifications.append({
            "date": datetime.now().isoformat(timespec="seconds"),
            "compte": self.email,
            "destinataire": destinataire,
            "role": role,
            "sujet": sujet,
            "contenu": contenu,
        })
        self.journaliser("système", f"Notification envoyée à {role} ({destinataire}) : {sujet}")
        notifier([destinataire], sujet)  # affichage dans le terminal


def notifier(destinataires: list[str], message: str) -> None:
    # Affichage dans le terminal ; l'envoi réel par e-mail viendrait ici (smtplib)
    for d in destinataires:
        print(f"  [MAIL] à {d} : {message}")


def _exiger_etat(compte: Compte, attendu: Etat) -> None:
    if compte.etat is not attendu:
        raise ValueError(
            f"Action impossible dans l'état {compte.etat.value} (attendu : {attendu.value})"
        )


def _recapitulatif(compte: Compte) -> str:
    return (
        f"Collaborateur : {compte.email}\n"
        f"Manager : {compte.manager_email}\n"
        f"Statut du matériel : {compte.materiel}\n"
        f"Date de création : {compte.date_creation:%d/%m/%Y à %H:%M}"
    )


# ---------- 1. Arrivée ----------

def creer_compte(compte: Compte, materiel_disponible: bool) -> None:
    """Étape IT : vérifier le matériel avant de créer le compte."""
    _exiger_etat(compte, Etat.DEMANDE_CREEE)
    if not materiel_disponible:
        compte.materiel = "en attente"
        compte.changer_etat(Etat.EN_ATTENTE_MATERIEL, "IT", "demande d'investissement lancée, dossier en pause")
        compte.envoyer(
            IT, "IT",
            f"Demande d'investissement : matériel pour {compte.email}",
            "Le poste n'est pas disponible. Merci de lancer l'achat.\n"
            "Le récapitulatif sera envoyé au manager dès la validation du matériel.",
        )
        return  # pas de récapitulatif tant que le matériel n'est pas validé
    compte.materiel = "disponible"
    compte.changer_etat(Etat.COMPTE_CREE, "IT", "matériel disponible")
    _finaliser_arrivee(compte)


def materiel_recu(compte: Compte) -> None:
    """Appelée quand le matériel arrive : le dossier reprend."""
    _exiger_etat(compte, Etat.EN_ATTENTE_MATERIEL)
    compte.materiel = "reçu"
    compte.changer_etat(Etat.COMPTE_CREE, "IT", "matériel reçu, reprise du dossier")
    _finaliser_arrivee(compte)


def _finaliser_arrivee(compte: Compte) -> None:
    compte.envoyer(
        compte.manager_email, "Manager",
        f"Récapitulatif : nouveau compte pour {compte.email}",
        _recapitulatif(compte),
    )
    compte.changer_etat(Etat.ACTIF, "système", "récapitulatif envoyé au manager")


# ---------- 2. Départ ----------

def demander_depart(compte: Compte, jours_suivi: int = 7, maintenant: datetime | None = None) -> None:
    _exiger_etat(compte, Etat.ACTIF)
    maintenant = maintenant or datetime.now()
    compte.changer_etat(Etat.DEPART_DEMANDE, "RH", "départ annoncé")
    compte.fin_suivi = maintenant + timedelta(days=jours_suivi)
    compte.changer_etat(Etat.BOITE_SUIVIE, "IT", f"boîte suivie jusqu'au {compte.fin_suivi:%d/%m/%Y}")


def verifier_relances_et_fermetures(comptes: list[Compte], maintenant: datetime | None = None) -> dict:
    """
    À exécuter régulièrement (cron, tâche planifiée, ou bouton de l'application).
    Renvoie le bilan : nombre de relances et de fermetures effectuées.
    """
    maintenant = maintenant or datetime.now()
    bilan = {"relances": 0, "fermetures": 0}
    for c in comptes:
        if c.etat is not Etat.BOITE_SUIVIE or c.fin_suivi is None:
            continue
        reste = c.fin_suivi - maintenant

        # a) Relance à IT et au manager, à J-2 ou après la date
        if reste <= timedelta(days=SEUIL_RELANCE_JOURS) and CLE_RELANCE not in c.relances_envoyees:
            c.relances_envoyees.add(CLE_RELANCE)
            bilan["relances"] += 1
            if reste <= timedelta(0):
                quand = "dès maintenant"
            else:
                quand = f"dans {math.ceil(reste.total_seconds() / 86400)} jour(s)"
            contenu = f"La boîte mail de {c.email} sera fermée {quand}. Fin du suivi : {c.fin_suivi:%d/%m/%Y}."
            c.envoyer(IT, "IT", f"Relance : fermeture de {c.email}", contenu)
            c.envoyer(c.manager_email, "Manager", f"Relance : fermeture de {c.email}", contenu)

        # b) Fermeture une fois la date de fin dépassée
        if reste <= timedelta(0):
            c.changer_etat(Etat.FERME, "système", "fin du suivi, compte fermé")
            bilan["fermetures"] += 1
            contenu = f"Le compte de {c.email} est fermé. Fin du suivi : {c.fin_suivi:%d/%m/%Y}."
            c.envoyer(IT, "IT", f"Compte fermé : {c.email}", contenu)
            c.envoyer(c.manager_email, "Manager", f"Compte fermé : {c.email}", contenu)
    return bilan


# ---------- Démo ----------

if __name__ == "__main__":
    c1 = Compte("ali@entreprise.com", "manager.lille@entreprise.com")
    creer_compte(c1, materiel_disponible=False)
    materiel_recu(c1)
    demander_depart(c1, jours_suivi=7)
    print(verifier_relances_et_fermetures([c1], maintenant=c1.fin_suivi + timedelta(minutes=1)))
    print("Journal :")
    for ligne in c1.journal:
        print(" ", ligne)