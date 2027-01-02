"""Interface en ligne de commande.

Seule couche qui écrit sur stdout/stderr et lit l'horloge (pour la date du jour
par défaut). Aucune logique de calcul ici : elle délègue à metrics.py.

Codes de sortie :
  0 succès
  1 erreur de données ou d'utilisation (CSV invalide, ticket ou sprint inconnu...)
  2 erreur d'argument ou de commande absente (argparse termine avec SystemExit(2))
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path

from suivi_sprint.backlog import STATUTS, ecrire_backlog, lire_backlog
from suivi_sprint.csvutils import ErreurDonnees
from suivi_sprint.metrics import burndown, moyenne_glissante, velocites
from suivi_sprint.modeles import Sprint, Ticket
from suivi_sprint.sprints import lire_sprints

NOM_BACKLOG = "backlog.csv"
NOM_SPRINTS = "sprints.csv"
DOSSIER_PAR_DEFAUT = "data"


class ErreurCli(Exception):
    """Erreur d'utilisation attendue : message affiché tel quel, code de sortie 1."""


# --- Parsing des arguments -------------------------------------------------


def _date_iso(valeur: str) -> date:
    try:
        return date.fromisoformat(valeur)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"date invalide « {valeur} » (format AAAA-MM-JJ attendu)"
        ) from None


def _entier_strictement_positif(valeur: str) -> int:
    try:
        nombre = int(valeur)
    except ValueError:
        raise argparse.ArgumentTypeError(f"entier attendu (reçu : {valeur})") from None
    if nombre <= 0:
        raise argparse.ArgumentTypeError(f"entier strictement positif attendu (reçu : {nombre})")
    return nombre


def _entier_positif_ou_nul(valeur: str) -> int:
    try:
        nombre = int(valeur)
    except ValueError:
        raise argparse.ArgumentTypeError(f"entier attendu (reçu : {valeur})") from None
    if nombre < 0:
        raise argparse.ArgumentTypeError(f"entier positif ou nul attendu (reçu : {nombre})")
    return nombre


def construire_parseur() -> argparse.ArgumentParser:
    # Option commune, acceptée après le nom de la sous-commande.
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument(
        "--dossier",
        type=Path,
        default=Path(DOSSIER_PAR_DEFAUT),
        help=f"dossier contenant backlog.csv et sprints.csv (défaut : {DOSSIER_PAR_DEFAUT})",
    )

    parseur = argparse.ArgumentParser(
        prog="suivi-sprint",
        description="Suivi de backlog, vélocité et burndown de sprint (données en CSV).",
    )
    sous = parseur.add_subparsers(dest="commande", metavar="COMMANDE")

    p = sous.add_parser("lister", parents=[commun], help="afficher les tickets")
    p.add_argument("--sprint", help="ne garder que ce sprint")
    p.add_argument("--statut", choices=STATUTS, help="ne garder que ce statut")
    p.set_defaults(func=cmd_lister)

    p = sous.add_parser("ajouter", parents=[commun], help="ajouter un ticket")
    p.add_argument("titre", help="titre du ticket")
    p.add_argument("--id", help="identifiant (défaut : T-N, N suivant le plus grand)")
    p.add_argument("--estimation", type=_entier_positif_ou_nul, help="estimation en points")
    p.add_argument("--sprint", help="sprint de rattachement (doit exister)")
    p.add_argument("--assigne", help="personne assignée")
    p.add_argument("--statut", choices=STATUTS, default="backlog")
    p.add_argument(
        "--date", type=_date_iso, help="date de fin si statut termine (défaut : aujourd'hui)"
    )
    p.set_defaults(func=cmd_ajouter)

    p = sous.add_parser("statut", parents=[commun], help="changer le statut d'un ticket")
    p.add_argument("id", help="identifiant du ticket")
    p.add_argument("statut", choices=STATUTS)
    p.add_argument("--date", type=_date_iso, help="date de fin si termine (défaut : aujourd'hui)")
    p.set_defaults(func=cmd_statut)

    p = sous.add_parser(
        "assigner", parents=[commun], help="rattacher un ticket à un sprint, ou le retirer"
    )
    p.add_argument("id", help="identifiant du ticket")
    p.add_argument("sprint", nargs="?", help="nom du sprint (doit exister) ; absent avec --retirer")
    p.add_argument(
        "--retirer", action="store_true", help="retirer le ticket de son sprint (sans SPRINT)"
    )
    p.set_defaults(func=cmd_assigner)

    p = sous.add_parser(
        "velocite", parents=[commun], help="vélocité par sprint et moyenne glissante"
    )
    p.add_argument(
        "--n",
        type=_entier_strictement_positif,
        default=3,
        help="taille de la fenêtre de moyenne (défaut : 3)",
    )
    p.add_argument(
        "--date",
        type=_date_iso,
        help="date de référence : seuls les sprints finis avant cette date "
        "entrent dans la moyenne (défaut : aujourd'hui)",
    )
    p.set_defaults(func=cmd_velocite)

    p = sous.add_parser("burndown", parents=[commun], help="burndown d'un sprint")
    p.add_argument("sprint", help="nom du sprint")
    p.add_argument(
        "--jours-feries",
        type=_date_iso,
        action="append",
        default=None,
        metavar="AAAA-MM-JJ",
        help="jour férié à exclure (répétable)",
    )
    p.set_defaults(func=cmd_burndown)

    return parseur


# --- Point d'entrée --------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parseur = construire_parseur()
    args = parseur.parse_args(argv)

    if not hasattr(args, "func"):
        parseur.error("une commande est attendue (voir --help)")
    if args.commande == "assigner" and args.retirer == bool(args.sprint):
        parseur.error("assigner attend SPRINT, ou --retirer seul (pas les deux, pas aucun)")

    try:
        return args.func(args)
    except ErreurCli as erreur:
        _erreur(str(erreur))
    except ErreurDonnees as erreur:
        _erreur(str(erreur))
    except FileNotFoundError as erreur:
        _erreur(f"fichier introuvable : {erreur.filename}")
    except BrokenPipeError:
        # Le lecteur a fermé le tube (« | head ») : rien à signaler. Sans cette redirection,
        # Python afficherait une erreur en vidant stdout à la sortie.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    except OSError as erreur:
        # filename est absent quand l'écriture elle-même échoue, par exemple disque plein.
        if erreur.filename:
            _erreur(f"accès impossible : {erreur.filename} ({erreur.strerror})")
        else:
            _erreur(f"lecture ou écriture impossible ({erreur.strerror})")
    return 1


def point_entree() -> None:
    sys.exit(main())


def _erreur(message: str) -> None:
    print(f"erreur : {message}", file=sys.stderr)


def _avertir(avertissements: Sequence[str]) -> None:
    for avertissement in avertissements:
        print(f"avertissement : {avertissement}", file=sys.stderr)


# --- Chargement et écriture ------------------------------------------------


def _chemin(args: argparse.Namespace, nom: str) -> Path:
    return args.dossier / nom


def _trouver_ticket(tickets: Sequence[Ticket], identifiant: str) -> int:
    for index, ticket in enumerate(tickets):
        if ticket.id == identifiant:
            return index
    raise ErreurCli(f"ticket inconnu « {identifiant} »")


def _verifier_sprint_existe(args: argparse.Namespace, nom: str) -> None:
    noms = {s.nom for s in lire_sprints(_chemin(args, NOM_SPRINTS))}
    if nom not in noms:
        connus = ", ".join(sorted(noms)) or "aucun"
        raise ErreurCli(f"sprint inconnu « {nom} » (sprints connus : {connus})")


def _prochain_id(tickets: Sequence[Ticket]) -> str:
    numeros = [int(m.group(1)) for t in tickets if (m := re.fullmatch(r"T-(\d+)", t.id))]
    return f"T-{max(numeros, default=0) + 1}"


def _signaler_date_ignoree(args: argparse.Namespace) -> None:
    if args.date and args.statut != "termine":
        _avertir([f"--date ignorée : le statut « {args.statut} » n'a pas de date de fin"])


# --- Formatage -------------------------------------------------------------


def _tableau(entetes: Sequence[str], lignes: Sequence[Sequence[str]]) -> str:
    colonnes = list(zip(entetes, *lignes, strict=True)) if lignes else [(e,) for e in entetes]
    largeurs = [max(len(str(v)) for v in colonne) for colonne in colonnes]

    def ligne(valeurs: Sequence[str]) -> str:
        return "  ".join(
            str(v).ljust(largeur) for v, largeur in zip(valeurs, largeurs, strict=True)
        ).rstrip()

    return "\n".join([ligne(entetes), *(ligne(cellules) for cellules in lignes)])


# --- Commandes -------------------------------------------------------------


def cmd_lister(args: argparse.Namespace) -> int:
    tickets = lire_backlog(_chemin(args, NOM_BACKLOG))
    if args.sprint:
        _verifier_sprint_existe(args, args.sprint)
        tickets = [t for t in tickets if t.sprint == args.sprint]
    if args.statut:
        tickets = [t for t in tickets if t.statut == args.statut]

    if not tickets:
        print("Aucun ticket.")
        return 0

    lignes = [
        [
            t.id,
            t.titre,
            "" if t.estimation is None else str(t.estimation),
            t.statut,
            t.sprint or "",
            t.assigne or "",
        ]
        for t in tickets
    ]
    print(_tableau(["ID", "TITRE", "PTS", "STATUT", "SPRINT", "ASSIGNÉ"], lignes))
    return 0


def cmd_ajouter(args: argparse.Namespace) -> int:
    chemin = _chemin(args, NOM_BACKLOG)
    tickets = lire_backlog(chemin)

    # La lecture retire les espaces de début et de fin : on les retire avant d'écrire,
    # pour contrôler la valeur qui sera relue.
    titre = args.titre.strip()
    if not titre:
        raise ErreurCli("titre vide")
    if args.id is not None and not args.id.strip():
        raise ErreurCli("identifiant vide")
    nom_sprint = (args.sprint or "").strip() or None
    assigne = (args.assigne or "").strip() or None

    identifiant = args.id.strip() if args.id is not None else _prochain_id(tickets)
    if any(t.id == identifiant for t in tickets):
        raise ErreurCli(f"l'identifiant « {identifiant} » existe déjà")
    if nom_sprint:
        _verifier_sprint_existe(args, nom_sprint)

    _signaler_date_ignoree(args)
    date_fin = None
    if args.statut == "termine":
        date_fin = args.date or date.today()

    ticket = Ticket(
        id=identifiant,
        titre=titre,
        estimation=args.estimation,
        statut=args.statut,
        sprint=nom_sprint,
        assigne=assigne,
        date_fin=date_fin,
    )
    ecrire_backlog(chemin, [*tickets, ticket])
    print(f"Ticket {identifiant} ajouté.")
    return 0


def cmd_statut(args: argparse.Namespace) -> int:
    chemin = _chemin(args, NOM_BACKLOG)
    tickets = lire_backlog(chemin)
    index = _trouver_ticket(tickets, args.id)
    ticket = tickets[index]

    _signaler_date_ignoree(args)
    date_fin = None
    if args.statut == "termine":
        # Un ticket déjà terminé garde sa date, sauf si --date est fourni.
        date_fin = args.date or ticket.date_fin or date.today()

    nouveau = replace(ticket, statut=args.statut, date_fin=date_fin)
    tickets[index] = nouveau
    ecrire_backlog(chemin, tickets)
    print(f"{ticket.id} : {ticket.statut} → {nouveau.statut}")
    return 0


def cmd_assigner(args: argparse.Namespace) -> int:
    if not args.retirer:
        _verifier_sprint_existe(args, args.sprint)
    chemin = _chemin(args, NOM_BACKLOG)
    tickets = lire_backlog(chemin)
    index = _trouver_ticket(tickets, args.id)
    nouveau = None if args.retirer else args.sprint
    tickets[index] = replace(tickets[index], sprint=nouveau)
    ecrire_backlog(chemin, tickets)
    if args.retirer:
        print(f"{args.id} retiré de son sprint.")
    else:
        print(f"{args.id} rattaché au sprint {args.sprint}.")
    return 0


def cmd_velocite(args: argparse.Namespace) -> int:
    sprints = lire_sprints(_chemin(args, NOM_SPRINTS))
    tickets = lire_backlog(_chemin(args, NOM_BACKLOG))
    reference = args.date or date.today()

    resultat = velocites(sprints, tickets)
    _avertir(resultat.avertissements)

    ordonnes = sorted(sprints, key=lambda s: s.debut)
    lignes = [
        [
            s.nom,
            s.debut.isoformat(),
            s.fin.isoformat(),
            str(resultat.par_sprint[s.nom]),
            _etat_sprint(s, reference),
        ]
        for s in ordonnes
    ]
    if lignes:
        print(_tableau(["SPRINT", "DÉBUT", "FIN", "VÉLOCITÉ", "ÉTAT"], lignes))
    else:
        print("Aucun sprint.")

    # Seuls les sprints terminés avant la date de référence entrent dans la moyenne.
    termines = [s for s in ordonnes if s.fin < reference]
    valeurs = [resultat.par_sprint[s.nom] for s in termines]
    moyenne = moyenne_glissante(valeurs, args.n)
    if moyenne is None:
        print("\nMoyenne indisponible : aucun sprint terminé.")
    else:
        fenetre = min(args.n, len(valeurs))
        print(
            f"\nMoyenne glissante sur les {fenetre} derniers sprints terminés : {moyenne:.1f} pts"
        )
    return 0


def _etat_sprint(sprint: Sprint, reference: date) -> str:
    if sprint.fin < reference:
        return "terminé"
    if sprint.debut <= reference:
        return "en cours"
    return "à venir"


def cmd_burndown(args: argparse.Namespace) -> int:
    sprints = lire_sprints(_chemin(args, NOM_SPRINTS))
    sprint = next((s for s in sprints if s.nom == args.sprint), None)
    if sprint is None:
        connus = ", ".join(sorted(s.nom for s in sprints)) or "aucun"
        raise ErreurCli(f"sprint inconnu « {args.sprint} » (sprints connus : {connus})")

    tickets = lire_backlog(_chemin(args, NOM_BACKLOG))
    resultat = burndown(sprint, tickets, args.jours_feries or ())
    _avertir(resultat.avertissements)

    if not resultat.points:
        print(f"Sprint {sprint.nom} : aucun jour ouvré. Périmètre : {resultat.perimetre} pts.")
        return 0

    lignes = [
        [
            p.jour.isoformat(),
            str(p.restant),
            f"{p.ideal:.1f}",
            f"{p.ecart:+.1f}",
        ]
        for p in resultat.points
    ]
    print(_tableau(["JOUR", "RESTANT", "IDÉAL", "ÉCART"], lignes))
    print(
        f"\nSprint {sprint.nom} · périmètre : {resultat.perimetre} pts. "
        "Écart = restant − idéal (positif = en retard)."
    )
    return 0
