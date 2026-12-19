"""La version du paquet doit rester identique à celle de pyproject.toml."""

from __future__ import annotations

import tomllib
from pathlib import Path

from suivi_sprint import __version__


def test_version_du_paquet_egale_pyproject() -> None:
    racine = Path(__file__).resolve().parent.parent
    with (racine / "pyproject.toml").open("rb") as f:
        version = tomllib.load(f)["project"]["version"]

    assert __version__ == version
