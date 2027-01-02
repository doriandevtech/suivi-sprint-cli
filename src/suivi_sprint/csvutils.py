"""Outils CSV partagés : lecture validée, écriture atomique, conversions."""

from __future__ import annotations

import csv
import os
import tempfile
from collections.abc import Iterable, Iterator, Sequence
from datetime import date
from pathlib import Path


class ErreurDonnees(Exception):
    """CSV invalide. Le message indique le fichier et, si connue, la ligne."""

    def __init__(self, fichier: Path, ligne: int | None, message: str) -> None:
        self.fichier = fichier
        self.ligne = ligne
        self.detail = message
        repere = f"{fichier}:{ligne}" if ligne is not None else str(fichier)
        super().__init__(f"{repere} : {message}")


def lire_lignes(
    chemin: Path, colonnes: Sequence[str]
) -> Iterator[tuple[int, dict[str, str]]]:
    """Itère sur les lignes d'un CSV après vérification de l'en-tête.

    Renvoie pour chaque ligne son numéro (1 = en-tête) et ses valeurs,
    nettoyées des espaces et des valeurs manquantes.
    """
    try:
        # utf-8-sig : tolère le BOM ajouté par Excel.
        with chemin.open(newline="", encoding="utf-8-sig") as f:
            lecteur = csv.DictReader(f)
            entetes = lecteur.fieldnames
            if not entetes:
                raise ErreurDonnees(chemin, 1, "fichier vide ou sans en-tête")

            manquantes = [c for c in colonnes if c not in entetes]
            inconnues = [c for c in entetes if c not in colonnes]
            if manquantes:
                raise ErreurDonnees(
                    chemin, 1, f"colonnes manquantes : {', '.join(manquantes)}"
                )
            if inconnues:
                raise ErreurDonnees(
                    chemin, 1, f"colonnes inconnues : {', '.join(inconnues)}"
                )

            for ligne in lecteur:
                numero = lecteur.line_num
                if None in ligne:
                    raise ErreurDonnees(chemin, numero, "trop de colonnes")
                yield numero, {c: (ligne.get(c) or "").strip() for c in colonnes}
    except UnicodeDecodeError as erreur:
        raise ErreurDonnees(chemin, None, "fichier non encodé en UTF-8") from erreur
    except csv.Error as erreur:
        raise ErreurDonnees(chemin, None, f"CSV illisible ({erreur})") from erreur


def ecrire_csv_atomique(
    chemin: Path, colonnes: Sequence[str], lignes: Iterable[Sequence[str]]
) -> None:
    """Écrit un CSV via un fichier temporaire puis remplacement.

    En cas d'interruption, le fichier d'origine reste intact.
    """
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(
        dir=chemin.parent, prefix=f".{chemin.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            ecrivain = csv.writer(f)
            ecrivain.writerow(colonnes)
            ecrivain.writerows(lignes)
            # Force l'écriture sur disque avant le remplacement : sans cela, une
            # coupure de courant peut laisser un fichier vide ou tronqué.
            f.flush()
            os.fsync(f.fileno())
        if chemin.exists():
            # mkstemp crée un fichier en 0600 : on garde les droits d'origine.
            os.chmod(tmp, chemin.stat().st_mode & 0o777)
        os.replace(tmp, chemin)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def date_optionnelle(valeur: str) -> date | None:
    """'' -> None, 'AAAA-MM-JJ' -> date. Lève ValueError si le format est invalide."""
    if not valeur:
        return None
    return date.fromisoformat(valeur)


def entier_optionnel(valeur: str) -> int | None:
    """'' -> None, '5' -> 5. Lève ValueError si ce n'est pas un entier positif ou nul."""
    if not valeur:
        return None
    nombre = int(valeur)
    if nombre < 0:
        raise ValueError("valeur négative")
    return nombre


# Caractères qu'un tableur peut interpréter comme le début d'une formule.
_DEBUTS_FORMULE: tuple[str, ...] = ("=", "+", "-", "@", "'")
# Tabulation et retour chariot en tête : la lecture les retirerait avec les espaces.
_BLANCS_PROTEGES: tuple[str, ...] = ("\t", "\r")
# Apostrophe ajoutée devant une valeur à protéger.
_PREFIXE_NEUTRALISATION = "'"


def _a_neutraliser(valeur: str) -> bool:
    """Vrai si la valeur doit être protégée à l'écriture.

    La lecture retire les espaces de tête : on regarde donc le premier caractère
    non blanc. Une apostrophe en tête est aussi protégée, pour que la lecture
    puisse toujours distinguer une valeur protégée d'une valeur saisie telle quelle.
    """
    return valeur[:1] in _BLANCS_PROTEGES or valeur.lstrip()[:1] in _DEBUTS_FORMULE


def neutraliser_formule(valeur: str) -> str:
    """Protège une valeur contre l'injection de formule dans un tableur."""
    if _a_neutraliser(valeur):
        return _PREFIXE_NEUTRALISATION + valeur
    return valeur


def retirer_neutralisation(valeur: str) -> str:
    """Inverse ``neutraliser_formule`` : retire l'apostrophe de protection.

    Une apostrophe n'est retirée que si la valeur restante aurait été protégée,
    ce qui rend l'aller-retour exact pour toute valeur.
    """
    if valeur.startswith(_PREFIXE_NEUTRALISATION) and _a_neutraliser(valeur[1:]):
        return valeur[1:]
    return valeur


def formater_date(valeur: date | None) -> str:
    return valeur.isoformat() if valeur else ""


def formater_entier(valeur: int | None) -> str:
    return "" if valeur is None else str(valeur)
