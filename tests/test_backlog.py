from datetime import date
from pathlib import Path

import pytest

from suivi_sprint.backlog import Ticket, ecrire_backlog, lire_backlog
from suivi_sprint.csvutils import ErreurDonnees

ENTETE = "id,titre,estimation,statut,sprint,assigne,date_fin\n"


def ecrire_fixture(tmp_path: Path, contenu: str, nom: str = "backlog.csv") -> Path:
    chemin = tmp_path / nom
    chemin.write_text(contenu, encoding="utf-8")
    return chemin


def test_lecture_valide(tmp_path: Path) -> None:
    chemin = ecrire_fixture(
        tmp_path,
        ENTETE
        + "T-1,Login,3,termine,S1,alice,2026-03-02\n"
        + "T-2,Panier,5,en_cours,S1,bob,\n"
        + "T-3,Export,,backlog,,,\n",
    )

    tickets = lire_backlog(chemin)

    assert tickets == [
        Ticket("T-1", "Login", 3, "termine", "S1", "alice", date(2026, 3, 2)),
        Ticket("T-2", "Panier", 5, "en_cours", "S1", "bob", None),
        Ticket("T-3", "Export", None, "backlog", None, None, None),
    ]


def test_bom_excel_accepte(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"
    chemin.write_bytes(("﻿" + ENTETE + "T-1,Login,3,backlog,,,\n").encode("utf-8"))

    assert lire_backlog(chemin)[0].id == "T-1"


def test_fichier_vide(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, "")

    with pytest.raises(ErreurDonnees, match="sans en-tête"):
        lire_backlog(chemin)


def test_colonne_manquante(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, "id,titre,statut\nT-1,Login,backlog\n")

    with pytest.raises(ErreurDonnees, match="colonnes manquantes : estimation"):
        lire_backlog(chemin)


def test_colonne_inconnue(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE.rstrip() + ",pays\n")

    with pytest.raises(ErreurDonnees, match="colonnes inconnues : pays"):
        lire_backlog(chemin)


def test_statut_inconnu_donne_la_ligne(tmp_path: Path) -> None:
    chemin = ecrire_fixture(
        tmp_path,
        ENTETE + "T-1,Login,3,backlog,,,\nT-2,Panier,2,fini,,,\n",
    )

    with pytest.raises(ErreurDonnees) as info:
        lire_backlog(chemin)

    assert info.value.ligne == 3
    assert "statut inconnu « fini »" in info.value.detail


def test_termine_sans_date_fin_donne_ligne_et_identifiant(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "T-1,Login,3,termine,S1,,\n")

    with pytest.raises(ErreurDonnees) as info:
        lire_backlog(chemin)

    assert info.value.ligne == 2
    assert info.value.detail == "ticket T-1 terminé sans date_fin"


def test_estimation_non_entiere(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "T-1,Login,3.5,backlog,,,\n")

    with pytest.raises(ErreurDonnees, match="estimation invalide"):
        lire_backlog(chemin)


def test_estimation_negative(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "T-1,Login,-2,backlog,,,\n")

    with pytest.raises(ErreurDonnees, match="estimation invalide"):
        lire_backlog(chemin)


def test_date_fin_mal_formee(tmp_path: Path) -> None:
    chemin = ecrire_fixture(
        tmp_path, ENTETE + "T-1,Login,3,en_cours,S1,,02/03/2026\n"
    )

    with pytest.raises(ErreurDonnees, match="date_fin invalide"):
        lire_backlog(chemin)


def test_id_en_double(tmp_path: Path) -> None:
    chemin = ecrire_fixture(
        tmp_path,
        ENTETE + "T-1,Login,3,backlog,,,\nT-1,Panier,2,backlog,,,\n",
    )

    with pytest.raises(ErreurDonnees, match="id « T-1 » en double") as info:
        lire_backlog(chemin)

    assert info.value.ligne == 3


def test_trop_de_colonnes(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE + "T-1,Login,3,backlog,,,,extra\n")

    with pytest.raises(ErreurDonnees, match="trop de colonnes"):
        lire_backlog(chemin)


def test_aller_retour_ecriture_lecture(tmp_path: Path) -> None:
    tickets = [
        Ticket("T-1", "Login, avec virgule", 3, "termine", "S1", "alice", date(2026, 3, 2)),
        Ticket("T-2", "Export", None, "backlog", None, None, None),
    ]
    chemin = tmp_path / "backlog.csv"

    ecrire_backlog(chemin, tickets)

    assert lire_backlog(chemin) == tickets


def test_ecriture_ne_laisse_pas_de_fichier_temporaire(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"

    ecrire_backlog(chemin, [Ticket("T-1", "Login", 1, "backlog", None, None, None)])

    assert [p.name for p in tmp_path.iterdir()] == ["backlog.csv"]


def test_ecriture_conserve_les_droits_du_fichier(tmp_path: Path) -> None:
    chemin = ecrire_fixture(tmp_path, ENTETE)
    chemin.chmod(0o640)

    ecrire_backlog(chemin, [Ticket("T-1", "Login", 1, "backlog", None, None, None)])

    assert chemin.stat().st_mode & 0o777 == 0o640
