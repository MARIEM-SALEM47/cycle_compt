"""Interface web (Flask) pour le cycle de vie des comptes."""
import math
import re
from datetime import date, datetime, timedelta

from flask import Flask, flash, redirect, render_template, request, session, url_for

import workflows as wf
from cycle_compte import (
    Compte, Etat, creer_compte, demander_depart, materiel_recu,
    verifier_relances_et_fermetures,
)
from stockage import FICHIER_PAR_DEFAUT, charger, sauvegarder
from textes_wf import TEXTES_WF

FICHIER = FICHIER_PAR_DEFAUT

app = Flask(__name__)
app.secret_key = "change-moi"  # à changer avant tout usage réel

# ---------- Textes de l'interface (français / anglais) ----------
TEXTES = {
    "fr": {
        "app.nom": "Cycle de vie",
        "nav.aria": "Navigation principale",
        "nav.accueil": "Accueil",
        "nav.arrivee": "Nouvelle arrivée",
        "nav.notifications": "Notifications",
        "lang.aria": "Langue",
        "outil.skip": "Aller au contenu",
        "outil.theme_sombre": "Mode sombre",
        "outil.theme_clair": "Mode clair",
        "outil.texte_plus": "Texte A+",
        "outil.texte_normal": "Texte normal",
        "toast.fermer": "Fermer le message",
        "index.titre": "Tableau de bord",
        "index.sous": "Suivi des arrivées et des départs des collaborateurs.",
        "index.relances": "Lancer les relances et fermetures",
        "index.nouvelle": "Nouvelle arrivée",
        "index.stats_aria": "Statistiques",
        "actions.titre": "Actions en attente",
        "actions.rien": "Aucune action en attente. Tout est à jour.",
        "actions.materiel": "Matériel à valider pour {email}",
        "actions.fermeture": "Fermeture à effectuer : {email}",
        "actions.relance": "Relance à envoyer à IT et au manager : {email}",
        "sim.bandeau": "Simulation active : +{jours} jour(s)",
        "sim.reinit": "Réinitialiser le temps",
        "sim.titre": "Démonstration",
        "sim.texte": "Faites avancer le temps pour montrer les relances et les fermetures sans attendre.",
        "sim.label": "Jours à simuler",
        "sim.bouton": "Simuler le passage du temps",
        "stat.actifs": "Comptes actifs",
        "stat.attente": "En attente",
        "stat.fermes": "Comptes fermés",
        "stat.aucun_actif": "Aucun compte actif pour le moment.",
        "stat.aucun_attente": "Aucun compte en attente de matériel.",
        "stat.aucun_ferme": "Aucun compte fermé pour le moment.",
        "compte.manager": "Manager : {email}",
        "compte.fin": "Fin du suivi : {date}",
        "compte.sans_depart": "Aucun départ annoncé : suivi de la boîte mail inactif",
        "compte.fermeture_dans": "Fermeture dans {jours} jour(s)",
        "compte.fermeture_faire": "Fermeture à effectuer",
        "compte.historique": "Voir l'historique",
        "compte.historique_aria": "Voir l'historique de {email}",
        "compte.materiel": "Matériel reçu",
        "compte.materiel_aria": "Marquer le matériel reçu pour {email}",
        "compte.duree": "Durée du suivi (jours)",
        "compte.depart": "Annoncer le départ",
        "compte.depart_aria": "Annoncer le départ de {email}",
        "etape.aria": "Étapes du compte de {email}",
        "etape.demande": "Demande",
        "etape.materiel": "Matériel",
        "etape.actif": "Actif",
        "etape.depart": "Départ",
        "etape.ferme": "Fermé",
        "etape.fait": "terminée",
        "etape.courant": "étape actuelle",
        "badge.demande": "Demande",
        "badge.pause": "En pause",
        "badge.actif": "Actif",
        "badge.depart": "Départ",
        "badge.ferme": "Fermé",
        "vide.titre": "Aucun compte pour le moment",
        "vide.texte": "Créez une première demande d'arrivée pour commencer.",
        "vide.bouton": "Nouvelle arrivée",
        "arr.titre": "Nouvelle arrivée",
        "arr.sous": "Enregistrez la demande de création de compte d'un collaborateur.",
        "arr.email": "Adresse e-mail du collaborateur",
        "arr.email_aide": "Cette adresse sert d'identifiant du compte.",
        "arr.manager": "Adresse e-mail du manager",
        "arr.manager_aide": "Le manager recevra le récapitulatif du compte créé.",
        "arr.materiel": "Matériel disponible",
        "arr.materiel_aide": "Cochez si le poste est prêt. Sinon, une demande d'investissement sera lancée.",
        "arr.annuler": "Annuler",
        "arr.creer": "Créer la demande",
        "hist.titre": "Historique",
        "hist.manager": "Manager : {email}",
        "hist.retour": "Retour au tableau de bord",
        "hist.aria": "Historique du compte {email}",
        "hist.vide": "Aucun événement enregistré pour ce compte.",
        "notif.titre": "Notifications",
        "notif.sous": "Boîte de réception simulée : les messages qui seraient envoyés par e-mail.",
        "notif.aria": "Messages envoyés",
        "notif.a": "À : {dest}",
        "notif.vide_titre": "Aucun message pour le moment",
        "notif.vide_texte": "Les récapitulatifs et relances apparaîtront ici.",
        "flash.introuvable": "Compte introuvable : {email}",
        "flash.erreur": "Erreur : {message}",
        "flash.doublon": "Compte déjà existant : {email}",
        "flash.recap": "Récapitulatif envoyé au manager pour {email}.",
        "flash.pause": "Matériel absent : demande d'investissement envoyée à IT. Dossier en pause pour {email}.",
        "flash.materiel": "Matériel reçu : récapitulatif envoyé au manager.",
        "flash.depart": "Départ annoncé : suivi de la boîte mail pendant {jours} jour(s).",
        "flash.verif": "{relances} relance(s) envoyée(s), {fermetures} compte(s) fermé(s).",
        "flash.simul": "Simulation : +{jours} jour(s) ajoutés. Total simulé : +{total} jour(s).",
        "flash.reinit": "Simulation réinitialisée.",
        "etat.demande_creee": "Demande créée",
        "etat.en_attente_materiel": "Compte en pause : matériel absent",
        "etat.compte_cree": "Compte créé",
        "etat.actif": "Compte actif",
        "etat.depart_demande": "Départ annoncé",
        "etat.boite_suivie": "Suivi de la boîte mail démarré",
        "etat.ferme": "Compte fermé",
        "acteur.RH": "RH",
        "acteur.IT": "IT",
        "acteur.système": "Système",
    },
    "en": {
        "app.nom": "Lifecycle",
        "nav.aria": "Main navigation",
        "nav.accueil": "Home",
        "nav.arrivee": "New arrival",
        "nav.notifications": "Notifications",
        "lang.aria": "Language",
        "outil.skip": "Skip to content",
        "outil.theme_sombre": "Dark mode",
        "outil.theme_clair": "Light mode",
        "outil.texte_plus": "Larger text",
        "outil.texte_normal": "Normal text",
        "toast.fermer": "Close message",
        "index.titre": "Dashboard",
        "index.sous": "Tracking arrivals and departures of team members.",
        "index.relances": "Run reminders and closures",
        "index.nouvelle": "New arrival",
        "index.stats_aria": "Statistics",
        "actions.titre": "Pending actions",
        "actions.rien": "No pending action. Everything is up to date.",
        "actions.materiel": "Equipment to validate for {email}",
        "actions.fermeture": "Closure due: {email}",
        "actions.relance": "Reminder to send to IT and manager: {email}",
        "sim.bandeau": "Simulation active: +{jours} day(s)",
        "sim.reinit": "Reset time",
        "sim.titre": "Demo",
        "sim.texte": "Fast-forward time to show reminders and closures without waiting.",
        "sim.label": "Days to simulate",
        "sim.bouton": "Simulate time passing",
        "stat.actifs": "Active accounts",
        "stat.attente": "Pending",
        "stat.fermes": "Closed accounts",
        "stat.aucun_actif": "No active account yet.",
        "stat.aucun_attente": "No account waiting for equipment.",
        "stat.aucun_ferme": "No closed account yet.",
        "compte.manager": "Manager: {email}",
        "compte.fin": "Monitoring ends: {date}",
        "compte.sans_depart": "No departure announced: mailbox monitoring inactive",
        "compte.fermeture_dans": "Closing in {jours} day(s)",
        "compte.fermeture_faire": "Closure due",
        "compte.historique": "View history",
        "compte.historique_aria": "View history for {email}",
        "compte.materiel": "Equipment received",
        "compte.materiel_aria": "Mark equipment as received for {email}",
        "compte.duree": "Monitoring period (days)",
        "compte.depart": "Announce departure",
        "compte.depart_aria": "Announce departure for {email}",
        "etape.aria": "Steps for the account {email}",
        "etape.demande": "Request",
        "etape.materiel": "Equipment",
        "etape.actif": "Active",
        "etape.depart": "Departure",
        "etape.ferme": "Closed",
        "etape.fait": "done",
        "etape.courant": "current step",
        "badge.demande": "Request",
        "badge.pause": "On hold",
        "badge.actif": "Active",
        "badge.depart": "Departure",
        "badge.ferme": "Closed",
        "vide.titre": "No account yet",
        "vide.texte": "Create a first arrival request to get started.",
        "vide.bouton": "New arrival",
        "arr.titre": "New arrival",
        "arr.sous": "Register an account creation request for a team member.",
        "arr.email": "Team member's email address",
        "arr.email_aide": "This address is the account identifier.",
        "arr.manager": "Manager's email address",
        "arr.manager_aide": "The manager will receive the account summary.",
        "arr.materiel": "Equipment available",
        "arr.materiel_aide": "Tick if the workstation is ready. Otherwise, a purchase request will be raised.",
        "arr.annuler": "Cancel",
        "arr.creer": "Create request",
        "hist.titre": "History",
        "hist.manager": "Manager: {email}",
        "hist.retour": "Back to dashboard",
        "hist.aria": "History for account {email}",
        "hist.vide": "No event recorded for this account.",
        "notif.titre": "Notifications",
        "notif.sous": "Simulated inbox: messages that would be sent by email.",
        "notif.aria": "Sent messages",
        "notif.a": "To: {dest}",
        "notif.vide_titre": "No messages yet",
        "notif.vide_texte": "Summaries and reminders will appear here.",
        "flash.introuvable": "Account not found: {email}",
        "flash.erreur": "Error: {message}",
        "flash.doublon": "Account already exists: {email}",
        "flash.recap": "Summary sent to the manager for {email}.",
        "flash.pause": "Equipment missing: purchase request sent to IT. File on hold for {email}.",
        "flash.materiel": "Equipment received: summary sent to the manager.",
        "flash.depart": "Departure announced: mailbox monitored for {jours} day(s).",
        "flash.verif": "{relances} reminder(s) sent, {fermetures} account(s) closed.",
        "flash.simul": "Simulation: +{jours} day(s) added. Total simulated: +{total} day(s).",
        "flash.reinit": "Simulation reset.",
        "etat.demande_creee": "Request created",
        "etat.en_attente_materiel": "Account on hold: equipment missing",
        "etat.compte_cree": "Account created",
        "etat.actif": "Account active",
        "etat.depart_demande": "Departure announced",
        "etat.boite_suivie": "Mailbox monitoring started",
        "etat.ferme": "Account closed",
        "acteur.RH": "HR",
        "acteur.IT": "IT",
        "acteur.système": "System",
    },
}

# Ajoute les textes des pages Workflows et Tâches
for _langue, _textes in TEXTES_WF.items():
    TEXTES[_langue].update(_textes)

ICONES_ETAT = {
    "demande_creee": "bi-file-earmark-plus",
    "en_attente_materiel": "bi-hourglass-split",
    "compte_cree": "bi-pc-display",
    "actif": "bi-person-check",
    "depart_demande": "bi-box-arrow-right",
    "boite_suivie": "bi-envelope-open",
    "ferme": "bi-lock",
}

LIGNE_JOURNAL = re.compile(r"^\[(?P<date>[^\]]+)\] (?P<acteur>[^:]+): (?P<texte>.*)$")
CHANGEMENT = re.compile(r"^(?P<avant>\S+) -> (?P<apres>\S+)\s*(?P<detail>.*)$")


def _langue() -> str:
    """Langue choisie par l'utilisateur, français par défaut."""
    code = session.get("lang", "fr")
    return code if code in TEXTES else "fr"


def t(cle: str, **valeurs) -> str:
    """Renvoie le texte dans la langue choisie, avec repli sur le français."""
    texte = TEXTES[_langue()].get(cle) or TEXTES["fr"].get(cle, cle)
    return texte.format(**valeurs)


@app.context_processor
def injecter_textes():
    return {"t": t, "lang": _langue()}


def _trouver(comptes, email):
    return next((c for c in comptes if c.email == email), None)


def _decalage() -> int:
    """Nombre de jours simulés, gardé dans la session du navigateur."""
    return int(session.get("decalage", 0))


def _maintenant() -> datetime:
    return datetime.now() + timedelta(days=_decalage())


def _entier(valeur, defaut=7, minimum=1, maximum=365) -> int:
    try:
        n = int(valeur)
    except (TypeError, ValueError):
        return defaut
    return min(max(n, minimum), maximum)


def _jours_restants(c: Compte, maintenant: datetime):
    if c.fin_suivi is None:
        return None
    return max(0, math.ceil((c.fin_suivi - maintenant).total_seconds() / 86400))


def _actions_en_attente(comptes, restants):
    """Liste ce qui doit être traité, pour que personne ne soit oublié."""
    actions = []
    for c in comptes:
        if c.etat is Etat.EN_ATTENTE_MATERIEL:
            actions.append({"icone": "bi-laptop", "texte": t("actions.materiel", email=c.email)})
        elif c.etat is Etat.BOITE_SUIVIE and c.fin_suivi:
            jours = restants[c.email]
            if jours == 0:
                actions.append({"icone": "bi-lock", "texte": t("actions.fermeture", email=c.email)})
            elif jours <= 2 and 2 not in c.relances_envoyees:
                actions.append({"icone": "bi-bell", "texte": t("actions.relance", email=c.email)})
    return actions


def _action(action, email, succes):
    comptes = charger(FICHIER)
    c = _trouver(comptes, email)
    if c is None:
        flash(t("flash.introuvable", email=email), "erreur")
        return redirect(url_for("index"))
    try:
        action(c)
    except ValueError as e:
        flash(t("flash.erreur", message=e), "erreur")
        return redirect(url_for("index"))
    sauvegarder(comptes, FICHIER)
    flash(succes)
    return redirect(url_for("index"))


def _evenements(compte: Compte):
    """Transforme le journal du compte en événements lisibles, du plus récent au plus ancien."""
    evenements = []
    for ligne in compte.journal:
        m = LIGNE_JOURNAL.match(ligne)
        if not m:
            continue
        date_evt = datetime.fromisoformat(m["date"])
        changement = CHANGEMENT.match(m["texte"])
        if changement:
            apres = changement["apres"]
            description = t(f"etat.{apres}")
            if changement["detail"]:
                description += f" : {changement['detail']}"
            icone = ICONES_ETAT.get(apres, "bi-circle")
        else:
            description = m["texte"]
            icone = "bi-envelope" if m["texte"].startswith("Notification") else "bi-chat-left-text"
        evenements.append({
            "date": date_evt.strftime("%d/%m/%Y %H:%M"),
            "date_iso": date_evt.isoformat(),
            "acteur": t(f"acteur.{m['acteur']}"),
            "description": description,
            "icone": icone,
        })
    return list(reversed(evenements))


# ---------- Pages existantes ----------

@app.route("/")
def index():
    comptes = charger(FICHIER)
    maintenant = _maintenant()
    restants = {c.email: _jours_restants(c, maintenant) for c in comptes}
    return render_template(
        "index.html",
        comptes=comptes,
        restants=restants,
        actions=_actions_en_attente(comptes, restants),
        decalage=_decalage(),
    )


@app.route("/arrivee", methods=["GET", "POST"])
def arrivee():
    if request.method == "POST":
        comptes = charger(FICHIER)
        email = request.form["email"].strip()
        if _trouver(comptes, email):
            flash(t("flash.doublon", email=email), "erreur")
            return redirect(url_for("arrivee"))
        role = request.form.get("role", "developpeur")
        if role not in wf.MODELES_PAR_DEFAUT:
            role = "developpeur"
        c = Compte(email, request.form["manager"].strip())
        c.journaliser("RH", f"Demande d'arrivée créée pour {email}")
        comptes.append(c)
        creer_compte(c, materiel_disponible="materiel" in request.form)
        sauvegarder(comptes, FICHIER)
        wf.assigner(email, role, _maintenant())
        if c.etat is Etat.ACTIF:
            flash(t("flash.recap", email=email))
        else:
            flash(t("flash.pause", email=email))
        return redirect(url_for("index"))
    return render_template("arrivee.html", roles=wf.modeles())


@app.route("/compte/<email>/historique")
def historique(email):
    comptes = charger(FICHIER)
    c = _trouver(comptes, email)
    if c is None:
        flash(t("flash.introuvable", email=email), "erreur")
        return redirect(url_for("index"))
    return render_template("historique.html", compte=c, evenements=_evenements(c))


@app.route("/notifications")
def notifications():
    comptes = charger(FICHIER)
    messages = [dict(n) for c in comptes for n in c.notifications]
    messages.sort(key=lambda n: n["date"], reverse=True)
    for m in messages:
        m["date_affichee"] = datetime.fromisoformat(m["date"]).strftime("%d/%m/%Y %H:%M")
    return render_template("notifications.html", messages=messages)


@app.route("/langue/<code>")
def langue(code):
    if code in TEXTES:
        session["lang"] = code
    return redirect(url_for("index"))


# ---------- Workflows (modèles par rôle) ----------

@app.route("/workflows")
def workflows_index():
    return redirect(url_for("workflow_editer", role="developpeur"))


@app.route("/workflows/<role>", methods=["GET", "POST"])
def workflow_editer(role):
    if role not in wf.MODELES_PAR_DEFAUT:
        flash(t("flash.introuvable", email=role), "erreur")
        return redirect(url_for("index"))

    if request.method == "POST":
        bruts = [
            {"titre": titre, "responsable": resp, "type": typ, "decalage": dec}
            for titre, resp, typ, dec in zip(
                request.form.getlist("titre"),
                request.form.getlist("responsable"),
                request.form.getlist("type"),
                request.form.getlist("decalage"),
            )
        ]
        try:
            wf.publier(role, bruts)
        except ValueError as e:
            flash(t("flash.erreur", message=e), "erreur")
            return redirect(url_for("workflow_editer", role=role))
        flash(t("wf.publie", role=wf.modeles()[role]["libelle"]))
        return redirect(url_for("workflow_editer", role=role))

    modeles = wf.modeles()
    lignes = list(modeles[role]["taches"]) + [
        {"titre": "", "responsable": "IT", "type": "tache", "decalage": 0} for _ in range(3)
    ]
    try:
        jour = date.fromisoformat(request.args.get("arrivee", ""))
    except ValueError:
        jour = _maintenant().date()
    apercu = sorted(wf.instancier(role, jour), key=lambda x: x["echeance"])
    return render_template(
        "workflow.html",
        modeles=modeles,
        role=role,
        lignes=lignes,
        responsables=wf.RESPONSABLES,
        types=wf.TYPES,
        apercu=apercu,
        arrivee=jour.isoformat(),
    )


# ---------- Tâches d'un compte ----------

@app.route("/compte/<email>/taches")
def taches_compte(email):
    comptes = charger(FICHIER)
    c = _trouver(comptes, email)
    if c is None:
        flash(t("flash.introuvable", email=email), "erreur")
        return redirect(url_for("index"))
    donnees = wf.taches_de(email)
    liste = donnees["taches"] if donnees else []
    return render_template(
        "taches.html",
        compte=c,
        donnees=donnees,
        progression=wf.progression(liste),
        retard=wf.en_retard(liste, _maintenant().date()),
        types=wf.TYPES,
    )


@app.post("/compte/<email>/taches/<int:index>")
def cocher_tache(email, index):
    try:
        wf.cocher(email, index, "faite" in request.form)
    except ValueError as e:
        flash(t("flash.erreur", message=e), "erreur")
        return redirect(url_for("taches_compte", email=email))
    flash(t("wf.coche"))
    return redirect(url_for("taches_compte", email=email))


# ---------- Actions ----------

@app.post("/materiel")
def materiel():
    return _action(materiel_recu, request.form["email"], t("flash.materiel"))


@app.post("/depart")
def depart():
    jours = _entier(request.form.get("jours"), defaut=7)
    return _action(
        lambda c: demander_depart(c, jours_suivi=jours, maintenant=_maintenant()),
        request.form["email"],
        t("flash.depart", jours=jours),
    )


@app.post("/verifier")
def verifier():
    comptes = charger(FICHIER)
    bilan = verifier_relances_et_fermetures(comptes, maintenant=_maintenant())
    sauvegarder(comptes, FICHIER)
    flash(t("flash.verif", relances=bilan["relances"], fermetures=bilan["fermetures"]))
    return redirect(url_for("index"))


@app.post("/simuler")
def simuler():
    jours = _entier(request.form.get("jours"), defaut=7)
    session["decalage"] = _decalage() + jours
    flash(t("flash.simul", jours=jours, total=_decalage()))
    return redirect(url_for("index"))


@app.post("/simuler/reinitialiser")
def reinitialiser():
    session["decalage"] = 0
    flash(t("flash.reinit"))
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
