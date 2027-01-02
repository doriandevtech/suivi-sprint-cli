"""Saisies et fichiers invalides : message clair, code de sortie, backlog intact."""

import errno
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from suivi_sprint.backlog import lire_backlog
from suivi_sprint.cli import main
from suivi_sprint.metrics import jours_ouvres

EXEMPLES = Path(__file__).resolve().parent.parent / "exemples"


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    for nom in ("backlog.csv", "sprints.csv"):
        shutil.copy(EXEMPLES / nom, tmp_path / nom)
    return tmp_path


def lancer(dossier: Path, *args: str) -> int:
    return main([*args, "--dossier", str(dossier)])


def test_estimation_negative_refusee_sans_toucher_au_backlog(dossier: Path) -> None:
    avant = (dossier / "backlog.csv").read_bytes()

    with pytest.raises(SystemExit) as info:
        lancer(dossier, "ajouter", "Titre", "--estimation", "-3")

    assert info.value.code == 2
    assert (dossier / "backlog.csv").read_bytes() == avant


@pytest.mark.parametrize(
    "args",
    [
        ["   "],
        [""],
        ["Titre", "--id", "   "],
        ["Titre", "--id", ""],
        ["Titre", "--id", " DEMO-1"],
    ],
)
def test_ajout_invalide_refuse_sans_toucher_au_backlog(dossier: Path, args: list[str]) -> None:
    avant = (dossier / "backlog.csv").read_bytes()

    assert lancer(dossier, "ajouter", *args) == 1
    assert (dossier / "backlog.csv").read_bytes() == avant


def test_ajout_retire_les_espaces_comme_la_lecture(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = lancer(
        dossier,
        "ajouter",
        "  Titre  ",
        "--id",
        " X-1 ",
        "--sprint",
        " S1 ",
        "--assigne",
        "  ",
    )

    ticket = lire_backlog(dossier / "backlog.csv")[-1]
    assert code == 0
    assert (ticket.id, ticket.titre, ticket.sprint, ticket.assigne) == ("X-1", "Titre", "S1", None)
    assert "Ticket X-1 ajouté." in capsys.readouterr().out


def test_jours_ouvres_jusqu_a_la_derniere_date_possible() -> None:
    assert jours_ouvres(date(9999, 12, 30), date.max) == [date(9999, 12, 30), date.max]


def test_csv_non_utf8(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (dossier / "backlog.csv").write_bytes(
        b"id,titre,estimation,statut,sprint,assigne,date_fin\nA,\xe9,1,backlog,,,\n"
    )

    assert lancer(dossier, "lister") == 1
    erreur = capsys.readouterr().err
    assert "backlog.csv" in erreur and "UTF-8" in erreur


def test_csv_illisible_par_le_module_csv(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Champ plus long que la limite du module csv (131 072 caractères).
    (dossier / "backlog.csv").write_text(
        "id,titre,estimation,statut,sprint,assigne,date_fin\nA,"
        + "x" * 200_000
        + ",1,backlog,,,\n",
        encoding="utf-8",
    )

    assert lancer(dossier, "lister") == 1
    assert "CSV illisible" in capsys.readouterr().err


def test_backlog_qui_est_un_dossier(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (dossier / "backlog.csv").unlink()
    (dossier / "backlog.csv").mkdir()

    assert lancer(dossier, "lister") == 1
    assert "accès impossible" in capsys.readouterr().err


def test_lister_un_sprint_inconnu(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert lancer(dossier, "lister", "--sprint", "S9") == 1
    assert "sprint inconnu" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["ajouter", "Titre", "--date", "2027-01-05"],
        ["statut", "DEMO-1", "en_cours", "--date", "2027-01-05"],
    ],
)
def test_date_ignoree_signalee(
    dossier: Path, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    assert lancer(dossier, *args) == 0
    assert "--date ignorée" in capsys.readouterr().err


def test_disque_plein_donne_un_message_sans_none(
    dossier: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def disque_plein(fd: int) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    avant = (dossier / "backlog.csv").read_bytes()
    monkeypatch.setattr(os, "fsync", disque_plein)

    assert lancer(dossier, "ajouter", "Titre") == 1
    erreur = capsys.readouterr().err
    assert "No space left" in erreur and "None" not in erreur
    assert (dossier / "backlog.csv").read_bytes() == avant


def test_sortie_coupee_par_le_lecteur_reste_silencieuse(dossier: Path) -> None:
    with (dossier / "backlog.csv").open("a", encoding="utf-8") as f:
        f.writelines(f"Z-{i},Titre {i},1,backlog,,,\n" for i in range(20_000))

    processus = subprocess.Popen(
        [sys.executable, "-m", "suivi_sprint", "lister", "--dossier", str(dossier)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={**os.environ, "PYTHONPATH": str(EXEMPLES.parent / "src")},
    )
    assert processus.stdout is not None and processus.stderr is not None
    processus.stdout.readline()
    processus.stdout.close()

    assert processus.stderr.read() == b""
    processus.stderr.close()
    processus.wait(timeout=30)
