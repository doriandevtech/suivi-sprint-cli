"""Lecture de sprints.csv."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from suivi_sprint.csvutils import (
    ErreurDonnees,
    date_optionnelle,
    entier_optionnel,
    lire_lignes,
)

COLONNES: tuple[str, ...] = ("nom", "debut", "fin", "capacite")


@dataclass(frozen=True)
class Sprint:
    nom: str
    debut: date
    fin: date
    capacite: int | None


def lire_sprints(chemin: Path) -> list[Sprint]:
    """Charge et valide sprints.csv. Lève ErreurDonnees à la première anomalie."""
    sprints: list[Sprint] = []
    noms_vus: set[str] = set()

    for numero, valeurs in lire_lignes(chemin, COLONNES):
        sprint = _sprint_depuis_valeurs(valeurs, chemin, numero)
        if sprint.nom in noms_vus:
            raise ErreurDonnees(chemin, numero, f"sprint « {sprint.nom} » en double")
        noms_vus.add(sprint.nom)
        sprints.append(sprint)

    return sprints


def _sprint_depuis_valeurs(
    valeurs: dict[str, str], chemin: Path, numero: int
) -> Sprint:
    def erreur(message: str) -> ErreurDonnees:
        return ErreurDonnees(chemin, numero, message)

    if not valeurs["nom"]:
        raise erreur("nom vide")

    try:
        debut = date_optionnelle(valeurs["debut"])
    except ValueError:
        raise erreur(
            f"debut invalide « {valeurs['debut']} » (format AAAA-MM-JJ attendu)"
        ) from None
    try:
        fin = date_optionnelle(valeurs["fin"])
    except ValueError:
        raise erreur(
            f"fin invalide « {valeurs['fin']} » (format AAAA-MM-JJ attendu)"
        ) from None
    if debut is None or fin is None:
        raise erreur("debut et fin sont obligatoires")
    if debut > fin:
        raise erreur(f"debut ({debut}) postérieur à fin ({fin})")

    try:
        capacite = entier_optionnel(valeurs["capacite"])
    except ValueError:
        raise erreur(
            f"capacite invalide « {valeurs['capacite']} » (entier positif attendu)"
        ) from None

    return Sprint(nom=valeurs["nom"], debut=debut, fin=fin, capacite=capacite)
