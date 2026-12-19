"""Lecture et écriture de backlog.csv."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from suivi_sprint.csvutils import (
    ErreurDonnees,
    date_optionnelle,
    ecrire_csv_atomique,
    entier_optionnel,
    formater_date,
    formater_entier,
    lire_lignes,
    neutraliser_formule,
    retirer_neutralisation,
)
from suivi_sprint.modeles import Ticket

STATUTS: tuple[str, ...] = ("backlog", "a_faire", "en_cours", "termine")
COLONNES: tuple[str, ...] = (
    "id",
    "titre",
    "estimation",
    "statut",
    "sprint",
    "assigne",
    "date_fin",
)


def lire_backlog(chemin: Path) -> list[Ticket]:
    """Charge et valide backlog.csv. Lève ErreurDonnees à la première anomalie."""
    tickets: list[Ticket] = []
    ids_vus: set[str] = set()

    for numero, valeurs in lire_lignes(chemin, COLONNES):
        ticket = _ticket_depuis_valeurs(valeurs, chemin, numero)
        if ticket.id in ids_vus:
            raise ErreurDonnees(chemin, numero, f"id « {ticket.id} » en double")
        ids_vus.add(ticket.id)
        tickets.append(ticket)

    return tickets


def ecrire_backlog(chemin: Path, tickets: Sequence[Ticket]) -> None:
    """Écrit backlog.csv de façon atomique.

    Les colonnes texte sont neutralisées contre l'injection de formule
    (voir ``csvutils.neutraliser_formule``) ; la lecture les restitue.
    """
    lignes = [
        [
            neutraliser_formule(t.id),
            neutraliser_formule(t.titre),
            formater_entier(t.estimation),
            t.statut,
            neutraliser_formule(t.sprint or ""),
            neutraliser_formule(t.assigne or ""),
            formater_date(t.date_fin),
        ]
        for t in tickets
    ]
    ecrire_csv_atomique(chemin, COLONNES, lignes)


def _ticket_depuis_valeurs(
    valeurs: dict[str, str], chemin: Path, numero: int
) -> Ticket:
    def erreur(message: str) -> ErreurDonnees:
        return ErreurDonnees(chemin, numero, message)

    # Restitue les valeurs neutralisées à l'écriture (round-trip exact).
    for colonne in ("id", "titre", "sprint", "assigne"):
        valeurs[colonne] = retirer_neutralisation(valeurs[colonne])

    if not valeurs["id"]:
        raise erreur("id vide")
    if not valeurs["titre"]:
        raise erreur("titre vide")

    statut = valeurs["statut"]
    if statut not in STATUTS:
        attendus = ", ".join(STATUTS)
        raise erreur(f"statut inconnu « {statut} » (attendus : {attendus})")

    try:
        estimation = entier_optionnel(valeurs["estimation"])
    except ValueError:
        raise erreur(
            f"estimation invalide « {valeurs['estimation']} » (entier positif attendu)"
        ) from None

    try:
        date_fin = date_optionnelle(valeurs["date_fin"])
    except ValueError:
        raise erreur(
            f"date_fin invalide « {valeurs['date_fin']} » (format AAAA-MM-JJ attendu)"
        ) from None

    if statut == "termine" and date_fin is None:
        raise erreur(f"ticket {valeurs['id']} terminé sans date_fin")

    return Ticket(
        id=valeurs["id"],
        titre=valeurs["titre"],
        estimation=estimation,
        statut=statut,
        sprint=valeurs["sprint"] or None,
        assigne=valeurs["assigne"] or None,
        date_fin=date_fin,
    )
