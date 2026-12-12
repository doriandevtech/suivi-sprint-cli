from collections.abc import Iterator
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
EXEMPLES = RACINE / "exemples"
DONNEES_REELLES = RACINE / "data"


def _etat(dossier: Path) -> dict[str, bytes]:
    """Contenu des CSV d'un dossier, ou vide s'il n'existe pas."""
    if not dossier.is_dir():
        return {}
    return {p.name: p.read_bytes() for p in sorted(dossier.glob("*.csv"))}


@pytest.fixture(autouse=True)
def proteger_donnees() -> Iterator[None]:
    """Garde-fou : aucun test ne doit modifier exemples/ ni créer data/.

    Les tests travaillent sur des copies dans un dossier temporaire (tmp_path).
    """
    avant_exemples = _etat(EXEMPLES)
    avant_reelles = _etat(DONNEES_REELLES)
    yield
    assert _etat(EXEMPLES) == avant_exemples, "un test a modifié exemples/"
    assert _etat(DONNEES_REELLES) == avant_reelles, "un test a modifié data/"
