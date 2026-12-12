from pathlib import Path

import pytest

from suivi_sprint import csvutils
from suivi_sprint.backlog import ecrire_backlog
from suivi_sprint.modeles import Ticket


class EcritureInterrompue:
    """Remplace csv.writer : écrit un début de fichier puis échoue, comme un disque plein."""

    def __init__(self, fichier, **_options) -> None:
        self._fichier = fichier

    def writerow(self, ligne) -> None:
        self._fichier.write(",".join(ligne) + "\n")

    def writerows(self, lignes) -> None:
        self._fichier.write("T-2,ligne a moitie")
        self._fichier.flush()
        raise OSError("disque plein simulé")


def test_echec_pendant_ecriture_conserve_le_fichier_d_origine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chemin = tmp_path / "backlog.csv"
    ecrire_backlog(chemin, [Ticket("T-1", "Login", 3, "backlog", None, None, None)])
    contenu_avant = chemin.read_bytes()

    monkeypatch.setattr(csvutils.csv, "writer", EcritureInterrompue)
    with pytest.raises(OSError, match="disque plein"):
        ecrire_backlog(chemin, [Ticket("T-2", "Export", 5, "backlog", None, None, None)])

    assert chemin.read_bytes() == contenu_avant
    assert [p.name for p in tmp_path.iterdir()] == ["backlog.csv"]


def test_echec_sans_fichier_d_origine_ne_cree_rien(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chemin = tmp_path / "backlog.csv"

    monkeypatch.setattr(csvutils.csv, "writer", EcritureInterrompue)
    with pytest.raises(OSError):
        ecrire_backlog(chemin, [Ticket("T-1", "Login", 3, "backlog", None, None, None)])

    assert not chemin.exists()
    assert list(tmp_path.iterdir()) == []
