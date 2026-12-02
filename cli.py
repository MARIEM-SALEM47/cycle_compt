"""Interface en ligne de commande : chaque commande charge, modifie puis sauvegarde."""
import argparse
from pathlib import Path

from cycle_compte import (
    Compte, creer_compte, materiel_recu,
    demander_depart, verifier_relances_et_fermetures,
)
from stockage import FICHIER_PAR_DEFAUT, charger, sauvegarder


def trouver(comptes: list[Compte], email: str) -> Compte:
    for c in comptes:
        if c.email == email:
            return c
    raise SystemExit(f"Compte introuvable : {email}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle de vie des comptes utilisateurs")
    parser.add_argument("--fichier", type=Path, default=FICHIER_PAR_DEFAUT)
    sous = parser.add_subparsers(dest="commande", required=True)

    p = sous.add_parser("arrivee", help="Créer une demande d'arrivée")
    p.add_argument("email")
    p.add_argument("manager")
    p.add_argument("--materiel", action="store_true", help="le matériel est disponible")

    p = sous.add_parser("materiel", help="Le matériel est arrivé")
    p.add_argument("email")

    p = sous.add_parser("depart", help="Annoncer un départ")
    p.add_argument("email")
    p.add_argument("--jours", type=int, default=30)

    sous.add_parser("verifier", help="Relances et fermetures (à planifier)")
    sous.add_parser("liste", help="Afficher les comptes")

    args = parser.parse_args()
    comptes = charger(args.fichier)

    try:
        if args.commande == "arrivee":
            if any(c.email == args.email for c in comptes):
                raise SystemExit(f"Compte déjà existant : {args.email}")
            c = Compte(args.email, args.manager)
            comptes.append(c)
            creer_compte(c, materiel_disponible=args.materiel)
        elif args.commande == "materiel":
            materiel_recu(trouver(comptes, args.email))
        elif args.commande == "depart":
            demander_depart(trouver(comptes, args.email), jours_suivi=args.jours)
        elif args.commande == "verifier":
            verifier_relances_et_fermetures(comptes)
        elif args.commande == "liste":
            for c in comptes:
                print(f"{c.email:30} {c.etat.value}")
            return  # lecture seule : pas de sauvegarde
    except ValueError as e:
        raise SystemExit(f"Erreur : {e}")

    sauvegarder(comptes, args.fichier)


if __name__ == "__main__":
    main()