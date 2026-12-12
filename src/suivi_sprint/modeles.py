"""Modèles de données partagés. Aucune I/O : importable par tous les modules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Ticket:
    id: str
    titre: str
    estimation: int | None
    statut: str
    sprint: str | None
    assigne: str | None
    date_fin: date | None


@dataclass(frozen=True)
class Sprint:
    nom: str
    debut: date
    fin: date
    capacite: int | None
