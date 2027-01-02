"""Vélocité, moyenne glissante et burndown.

Fonctions pures : aucune I/O, aucun accès à l'horloge. La date du jour n'est
jamais lue ici ; les dates nécessaires sont des paramètres.

Convention de signe : l'écart d'un jour est ``restant - idéal``.
Positif = en retard (il reste plus de points que prévu), négatif = en avance.

Avertissement « terminé sans date_fin » : le chargeur (backlog.py) rejette déjà ce
cas comme erreur de données. Cet avertissement est donc un garde-fou pour les
appels directs à la bibliothèque, avec des objets construits en mémoire. La CLI
ne peut pas l'atteindre.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from suivi_sprint.modeles import Sprint, Ticket


@dataclass(frozen=True)
class ResultatVelocite:
    """Points terminés par sprint, dans l'ordre chronologique (debut croissant)."""

    par_sprint: dict[str, int]
    avertissements: tuple[str, ...] = ()


@dataclass(frozen=True)
class PointBurndown:
    jour: date
    restant: int
    ideal: float
    # restant - ideal : positif = retard, négatif = avance.
    ecart: float


@dataclass(frozen=True)
class ResultatBurndown:
    sprint: str
    perimetre: int
    points: tuple[PointBurndown, ...]
    avertissements: tuple[str, ...] = ()


def velocites(sprints: Sequence[Sprint], tickets: Sequence[Ticket]) -> ResultatVelocite:
    """Vélocité de chaque sprint : somme des estimations des tickets terminés rattachés.

    L'attribution se fait par le champ ``sprint`` du ticket, pas par ``date_fin``.
    Un ticket terminé sans estimation compte 0 ; un ticket terminé sans
    ``date_fin`` compte quand même, mais produit un avertissement.
    """
    avertissements: list[str] = []
    par_sprint: dict[str, int] = {}

    for sprint in sorted(sprints, key=lambda s: s.debut):
        total = 0
        for ticket in tickets:
            if ticket.sprint != sprint.nom or ticket.statut != "termine":
                continue
            if ticket.estimation is None:
                avertissements.append(
                    f"{ticket.id} : terminé sans estimation, compté 0 point"
                )
            if ticket.date_fin is None:
                avertissements.append(
                    f"{ticket.id} : terminé sans date_fin, "
                    f"compté dans la vélocité de {sprint.nom}"
                )
            total += ticket.estimation or 0
        par_sprint[sprint.nom] = total

    return ResultatVelocite(par_sprint, tuple(avertissements))


def moyenne_glissante(valeurs: Sequence[float], n: int) -> float | None:
    """Moyenne des ``n`` dernières valeurs, en ordre chronologique.

    S'il y a moins de ``n`` valeurs, on moyenne toutes celles qui existent.
    Renvoie ``None`` s'il n'y a aucune valeur. Lève ``ValueError`` si ``n <= 0``.
    """
    if n <= 0:
        raise ValueError(f"n doit être strictement positif (reçu : {n})")
    if not valeurs:
        return None
    fenetre = valeurs[-n:]
    return sum(fenetre) / len(fenetre)


def jours_ouvres(
    debut: date, fin: date, jours_feries: Iterable[date] = ()
) -> list[date]:
    """Jours du lundi au vendredi entre ``debut`` et ``fin`` inclus, hors jours fériés.

    Renvoie une liste vide si ``fin`` est antérieure à ``debut``.
    """
    feries = set(jours_feries)
    jours: list[date] = []
    jour = debut
    while jour <= fin:
        if jour.weekday() < 5 and jour not in feries:
            jours.append(jour)
        # Sortie avant d'incrémenter : après date.max, il n'y a plus de date.
        if jour == fin:
            break
        jour += timedelta(days=1)
    return jours


def burndown(
    sprint: Sprint,
    tickets: Sequence[Ticket],
    jours_feries: Iterable[date] = (),
) -> ResultatBurndown:
    """Points restants jour par jour, avec la ligne idéale et l'écart.

    - Périmètre : somme des estimations de tous les tickets rattachés au sprint,
      quel que soit leur statut.
    - Restant d'un jour : périmètre moins les estimations des tickets terminés
      dont ``date_fin <= jour``. Un ticket terminé sans ``date_fin`` n'est jamais
      retiré du restant.
    - Idéal au jour k (1 à n sur les jours ouvrés) : ``périmètre * (1 - k / n)``.
    - Écart : ``restant - idéal`` (positif = retard).
    """
    jours = jours_ouvres(sprint.debut, sprint.fin, jours_feries)
    n = len(jours)
    rattaches = [t for t in tickets if t.sprint == sprint.nom]

    avertissements: list[str] = []
    perimetre = 0
    for ticket in rattaches:
        if ticket.estimation is None:
            avertissements.append(f"{ticket.id} : sans estimation, compté 0 point")
        perimetre += ticket.estimation or 0

        if ticket.statut != "termine":
            continue
        if ticket.date_fin is None:
            avertissements.append(
                f"{ticket.id} : terminé sans date_fin, "
                "jamais retiré du restant"
            )
        elif ticket.date_fin > sprint.fin:
            avertissements.append(
                f"{ticket.id} : terminé le {ticket.date_fin}, après la fin du sprint, "
                "restant non réduit"
            )

    points: list[PointBurndown] = []
    for k, jour in enumerate(jours, start=1):
        fait = sum(
            t.estimation or 0
            for t in rattaches
            if t.statut == "termine" and t.date_fin is not None and t.date_fin <= jour
        )
        restant = perimetre - fait
        ideal = perimetre * (1 - k / n)
        points.append(PointBurndown(jour, restant, ideal, restant - ideal))

    return ResultatBurndown(
        sprint=sprint.nom,
        perimetre=perimetre,
        points=tuple(points),
        avertissements=tuple(avertissements),
    )
