"""Injection de formule CSV : les valeurs à risque sont neutralisées à l'écriture.

Un titre qui commence par ``=``, ``+``, ``-``, ``@``, tabulation ou retour chariot,
espaces de tête compris, serait interprété comme une formule par Excel ou
LibreOffice. Le CSV écrit doit donc porter une apostrophe devant ces valeurs, et la
lecture doit la retirer pour que le round-trip soit exact.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from suivi_sprint.backlog import Ticket, ecrire_backlog, lire_backlog
from suivi_sprint.cli import main

ENTETE = "id,titre,estimation,statut,sprint,assigne,date_fin\n"

VALEURS_DELICATES = [
    '=HYPERLINK("http://example.com")',
    "+33 1 23",
    "-5 pts",
    "@SUM(A1:A9)",
    "\tcommence par tabulation",
    "\rcommence par retour chariot",
    " =1+1",
    "  -5 pts avec espaces de tête",
    "\t =x",
    " '=x",
    "'=apostrophe puis formule",
    "''double apostrophe",
    "'texte normal",
    "'  @x",
]


def _cellules_brutes(chemin: Path) -> list[list[str]]:
    """Lit le CSV tel qu'un tableur le verrait, sans aucune interprétation."""
    with chemin.open(newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def _declenche_formule(cellule: str) -> bool:
    """Vrai si un tableur interpréterait la cellule comme une formule.

    Les espaces de tête ne protègent pas : Excel et LibreOffice ignorent ce qui
    précède le premier caractère utile pour détecter une formule.
    """
    return cellule[:1] in ("\t", "\r") or cellule.lstrip()[:1] in ("=", "+", "-", "@")


def _ticket(titre: str) -> Ticket:
    return Ticket(
        id="T-1",
        titre=titre,
        estimation=2,
        statut="backlog",
        sprint=None,
        assigne=None,
        date_fin=None,
    )


@pytest.mark.parametrize("titre", VALEURS_DELICATES)
def test_titre_a_risque_ecrit_sans_formule(tmp_path: Path, titre: str) -> None:
    chemin = tmp_path / "backlog.csv"
    ecrire_backlog(chemin, [_ticket(titre)])

    titre_brut = _cellules_brutes(chemin)[1][1]

    assert not _declenche_formule(titre_brut)


@pytest.mark.parametrize("titre", VALEURS_DELICATES)
def test_round_trip_conserve_le_titre(tmp_path: Path, titre: str) -> None:
    chemin = tmp_path / "backlog.csv"
    ecrire_backlog(chemin, [_ticket(titre)])

    relu = lire_backlog(chemin)

    assert relu == [_ticket(titre)]


@pytest.mark.parametrize("titre", VALEURS_DELICATES)
def test_reecriture_stable(tmp_path: Path, titre: str) -> None:
    chemin = tmp_path / "backlog.csv"
    ecrire_backlog(chemin, [_ticket(titre)])
    premier = chemin.read_bytes()

    ecrire_backlog(chemin, lire_backlog(chemin))

    assert chemin.read_bytes() == premier


def test_espace_en_tete_ne_contourne_pas_la_protection(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"
    ecrire_backlog(chemin, [_ticket(" =1+1")])

    assert not _declenche_formule(_cellules_brutes(chemin)[1][1])
    assert lire_backlog(chemin)[0].titre == " =1+1"


def test_valeur_normale_inchangee_dans_le_fichier(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"
    ecrire_backlog(chemin, [_ticket("Créer la page de connexion")])

    assert _cellules_brutes(chemin)[1][1] == "Créer la page de connexion"


def test_lecture_tolere_un_ancien_fichier_protege(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"
    chemin.write_text(ENTETE + "T-1,'=x,2,backlog,,,\n", encoding="utf-8")

    assert lire_backlog(chemin)[0].titre == "=x"


def test_lecture_garde_une_apostrophe_ordinaire(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"
    chemin.write_text(ENTETE + "T-1,'texte,2,backlog,,,\n", encoding="utf-8")

    assert lire_backlog(chemin)[0].titre == "'texte"


def test_sprint_et_assigne_neutralises(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"
    ticket = Ticket(
        id="T-1",
        titre="Titre",
        estimation=None,
        statut="backlog",
        sprint="-S1",
        assigne="=bob",
        date_fin=None,
    )
    ecrire_backlog(chemin, [ticket])

    ligne = _cellules_brutes(chemin)[1]

    assert ligne[4] == "'-S1"
    assert ligne[5] == "'=bob"
    assert lire_backlog(chemin) == [ticket]


def test_cli_ajouter_neutralise_le_titre(tmp_path: Path) -> None:
    (tmp_path / "backlog.csv").write_text(ENTETE, encoding="utf-8")

    code = main(["ajouter", "=cmd|' /C calc'!A0", "--dossier", str(tmp_path)])

    assert code == 0
    ligne = _cellules_brutes(tmp_path / "backlog.csv")[1]
    assert ligne[1] == "'=cmd|' /C calc'!A0"
