from pathlib import Path

from suivi_sprint.backlog import lire_backlog
from suivi_sprint.sprints import lire_sprints

EXEMPLES = Path(__file__).resolve().parent.parent / "exemples"


def test_backlog_exemple_est_valide() -> None:
    tickets = lire_backlog(EXEMPLES / "backlog.csv")

    assert len(tickets) == 7


def test_sprints_exemple_est_valide() -> None:
    sprints = lire_sprints(EXEMPLES / "sprints.csv")

    assert [s.nom for s in sprints] == ["S1", "S2"]
