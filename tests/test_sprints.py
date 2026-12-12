from datetime import date
from pathlib import Path

import pytest

from suivi_sprint.csvutils import ErreurDonnees
from suivi_sprint.sprints import Sprint, lire_sprints

ENTETE = "nom,debut,fin,capacite\n"


def ecrire_fixture(tmp_path: Path, contenu: str) -> Path:
    chemin = tmp_path / "sprints.csv"
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


def test_lecture_valide(tmp_path: Path) -> None:
    chemin = ecrire_fixture(
        tmp_path,
        ENTETE + "S1,2026-03-02,2026-03-13,20\nS2,2026-03-16,2026-03-27,\n",
    )

    assert lire_sprints(chemin) == [
        Sprint("S1", date(2026, 3, 2), date(2026, 3, 13), 20),
        Sprint("S2", date(2026, 3, 16), date(2026, 3, 27), None),
    ]


def test_debut_apres_fin(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "S1,2026-03-13,2026-03-02,20\n")

    with pytest.raises(ErreurDonnees, match="postérieur à fin"):
        lire_sprints(chemin)


def test_dates_obligatoires(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "S1,,2026-03-13,20\n")

    with pytest.raises(ErreurDonnees, match="obligatoires"):
        lire_sprints(chemin)


def test_nom_en_double(tmp_path: Path) -> None:
    chemin = ecrire_fixture(
        tmp_path,
        ENTETE + "S1,2026-03-02,2026-03-13,20\nS1,2026-03-16,2026-03-27,\n",
    )

    with pytest.raises(ErreurDonnees, match="« S1 » en double") as info:
        lire_sprints(chemin)

    assert info.value.ligne == 3


def test_capacite_negative(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "S1,2026-03-02,2026-03-13,-5\n")

    with pytest.raises(ErreurDonnees, match="capacite invalide"):
        lire_sprints(chemin)
