"""Écriture durable : le contenu est forcé sur disque avant le remplacement.

Sans ``fsync`` avant ``os.replace``, une coupure de courant peut laisser le
fichier remplacé vide ou tronqué. Le test enregistre l'ordre des appels système.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from suivi_sprint.csvutils import ecrire_csv_atomique


def test_fsync_avant_remplacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    evenements: list[str] = []
    fsync_reel = os.fsync
    replace_reel = os.replace

    def fsync_espion(fd: int) -> None:
        evenements.append("fsync")
        fsync_reel(fd)

    def replace_espion(
        source: str | os.PathLike[str], cible: str | os.PathLike[str]
    ) -> None:
        evenements.append("replace")
        replace_reel(source, cible)

    monkeypatch.setattr(os, "fsync", fsync_espion)
    monkeypatch.setattr(os, "replace", replace_espion)

    ecrire_csv_atomique(tmp_path / "backlog.csv", ["id", "titre"], [["T-1", "Login"]])

    assert evenements == ["fsync", "replace"]


def test_contenu_ecrit_identique_avec_fsync(tmp_path: Path) -> None:
    chemin = tmp_path / "backlog.csv"

    ecrire_csv_atomique(chemin, ["id", "titre"], [["T-1", "Créer la page"]])

    assert chemin.read_bytes().decode("utf-8") == "id,titre\r\nT-1,Créer la page\r\n"


def test_fichier_original_intact_si_fsync_echoue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chemin = tmp_path / "backlog.csv"
    chemin.write_text("id,titre\r\nT-0,Ancien\r\n", encoding="utf-8")

    def fsync_en_echec(fd: int) -> None:
        raise OSError("disque plein")

    monkeypatch.setattr(os, "fsync", fsync_en_echec)

    with pytest.raises(OSError, match="disque plein"):
        ecrire_csv_atomique(chemin, ["id", "titre"], [["T-1", "Nouveau"]])

    assert chemin.read_bytes().decode("utf-8") == "id,titre\r\nT-0,Ancien\r\n"
    assert list(tmp_path.glob(".backlog.csv.*.tmp")) == []
