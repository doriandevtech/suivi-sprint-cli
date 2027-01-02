from datetime import date

import pytest

from suivi_sprint.metrics import (
    ResultatVelocite,
    burndown,
    jours_ouvres,
    moyenne_glissante,
    velocites,
)
from suivi_sprint.modeles import Sprint, Ticket

# Exemple chiffré validé à la main, aligné sur exemples/ (2027).
# S1 : lundi 4 au vendredi 15 janvier 2027 = 10 jours ouvrés, périmètre 13.
S1 = Sprint("S1", date(2027, 1, 4), date(2027, 1, 15), 12)
S2 = Sprint("S2", date(2027, 1, 18), date(2027, 1, 29), 12)


def ticket(
    id: str,
    estimation: int | None,
    statut: str = "backlog",
    sprint: str | None = None,
    date_fin: date | None = None,
) -> Ticket:
    return Ticket(id, f"Ticket {id}", estimation, statut, sprint, None, date_fin)


def exemple_tickets() -> list[Ticket]:
    return [
        ticket("DEMO-1", 5, "termine", "S1", date(2027, 1, 8)),
        ticket("DEMO-2", 3, "termine", "S1", date(2027, 1, 11)),
        ticket("DEMO-3", 2, "en_cours", "S1"),
        ticket("DEMO-4", 3, "a_faire", "S1"),
        ticket("DEMO-5", 5, "a_faire", "S2"),
        ticket("DEMO-6", 2, "backlog"),
        ticket("DEMO-7", 3, "backlog"),
    ]


# --- Vélocité -------------------------------------------------------------


def test_velocite_exemple_valide_a_la_main() -> None:
    resultat = velocites([S1, S2], exemple_tickets())

    assert resultat.par_sprint == {"S1": 8, "S2": 0}
    assert resultat.avertissements == ()


def test_velocite_backlog_vide() -> None:
    assert velocites([], []) == ResultatVelocite({}, ())


def test_velocite_sprint_sans_ticket_termine_vaut_zero() -> None:
    tickets = [ticket("T-1", 5, "en_cours", "S1")]

    assert velocites([S1], tickets).par_sprint == {"S1": 0}


def test_velocite_sprint_sans_aucun_ticket_vaut_zero() -> None:
    assert velocites([S1], []).par_sprint == {"S1": 0}


def test_velocite_ordonnee_par_debut_quel_que_soit_l_ordre_d_entree() -> None:
    resultat = velocites([S2, S1], exemple_tickets())

    assert list(resultat.par_sprint) == ["S1", "S2"]


def test_velocite_attribue_par_sprint_et_non_par_date() -> None:
    # Terminé le 1er février, mais rattaché à S1 : compte dans S1.
    tickets = [ticket("T-1", 4, "termine", "S1", date(2027, 2, 1))]

    assert velocites([S1], tickets).par_sprint == {"S1": 4}


def test_velocite_ticket_termine_sans_estimation_compte_zero_avec_avertissement() -> None:
    tickets = [ticket("T-1", None, "termine", "S1", date(2027, 1, 8))]

    resultat = velocites([S1], tickets)

    assert resultat.par_sprint == {"S1": 0}
    assert resultat.avertissements == ("T-1 : terminé sans estimation, compté 0 point",)


def test_velocite_ticket_termine_sans_date_fin_compte_avec_avertissement() -> None:
    tickets = [ticket("T-1", 5, "termine", "S1", None)]

    resultat = velocites([S1], tickets)

    assert resultat.par_sprint == {"S1": 5}
    assert resultat.avertissements == (
        "T-1 : terminé sans date_fin, compté dans la vélocité de S1",
    )


# --- Moyenne glissante -----------------------------------------------------


def test_moyenne_glissante_sur_deux_sprints() -> None:
    assert moyenne_glissante([8, 0], 2) == 4


def test_moyenne_glissante_moins_de_n_valeurs_utilise_toutes_les_valeurs() -> None:
    assert moyenne_glissante([8, 0], 3) == 4


def test_moyenne_glissante_ne_garde_que_les_n_dernieres() -> None:
    assert moyenne_glissante([1, 2, 3, 10], 2) == 6.5


def test_moyenne_glissante_sans_valeur_renvoie_none() -> None:
    assert moyenne_glissante([], 3) is None


@pytest.mark.parametrize("n", [0, -1])
def test_moyenne_glissante_n_non_positif_leve_value_error(n: int) -> None:
    with pytest.raises(ValueError, match="strictement positif"):
        moyenne_glissante([8, 0], n)


def test_moyenne_glissante_n_invalide_leve_meme_sans_valeur() -> None:
    with pytest.raises(ValueError):
        moyenne_glissante([], 0)


# --- Jours ouvrés ----------------------------------------------------------


def test_jours_ouvres_exclut_les_week_ends() -> None:
    assert len(jours_ouvres(S1.debut, S1.fin)) == 10


def test_jours_ouvres_sur_un_week_end_renvoie_les_jours_ouvres_seulement() -> None:
    jours = jours_ouvres(date(2027, 1, 8), date(2027, 1, 11))

    assert jours == [date(2027, 1, 8), date(2027, 1, 11)]


def test_jours_ouvres_sprint_uniquement_sur_un_week_end() -> None:
    # Samedi 9 et dimanche 10 janvier 2027 : aucun jour ouvré.
    assert jours_ouvres(date(2027, 1, 9), date(2027, 1, 10)) == []


def test_jours_ouvres_fin_avant_debut_renvoie_liste_vide() -> None:
    assert jours_ouvres(date(2027, 1, 15), date(2027, 1, 4)) == []


def test_jours_feries_retires_du_calcul() -> None:
    jours = jours_ouvres(S1.debut, S1.fin, [date(2027, 1, 6)])

    assert len(jours) == 9
    assert date(2027, 1, 6) not in jours


# --- Burndown : exemple chiffré -------------------------------------------


def test_burndown_exemple_valide_a_la_main() -> None:
    resultat = burndown(S1, exemple_tickets())

    assert resultat.perimetre == 13
    assert [p.restant for p in resultat.points] == [13, 13, 13, 13, 8, 5, 5, 5, 5, 5]
    assert [round(p.ideal, 1) for p in resultat.points] == [
        11.7,
        10.4,
        9.1,
        7.8,
        6.5,
        5.2,
        3.9,
        2.6,
        1.3,
        0.0,
    ]
    assert [round(p.ecart, 1) for p in resultat.points] == [
        1.3,
        2.6,
        3.9,
        5.2,
        1.5,
        -0.2,
        1.1,
        2.4,
        3.7,
        5.0,
    ]
    assert resultat.points[0].jour == date(2027, 1, 4)
    assert resultat.points[-1].jour == date(2027, 1, 15)
    assert resultat.avertissements == ()


def test_burndown_ecart_positif_signale_un_retard() -> None:
    resultat = burndown(S1, exemple_tickets())

    # Au jour 5 : restant 8, idéal 6.5 -> retard de 1.5 point.
    assert resultat.points[4].restant == 8
    assert resultat.points[4].ecart == pytest.approx(1.5)


def test_burndown_sprint_suivant_sans_ticket_termine() -> None:
    resultat = burndown(S2, exemple_tickets())

    assert resultat.perimetre == 5
    assert [p.restant for p in resultat.points] == [5] * 10
    assert resultat.points[0].ideal == pytest.approx(4.5)
    assert resultat.points[-1].ideal == pytest.approx(0.0)


def test_burndown_jours_feries_recalculent_la_ligne_ideale() -> None:
    resultat = burndown(S1, exemple_tickets(), jours_feries=[date(2027, 1, 6)])

    assert len(resultat.points) == 9
    assert resultat.points[0].ideal == pytest.approx(13 * (1 - 1 / 9))
    assert resultat.points[-1].ideal == pytest.approx(0.0)


# --- Burndown : cas limites ------------------------------------------------


def test_burndown_backlog_vide() -> None:
    resultat = burndown(S1, [])

    assert resultat.perimetre == 0
    assert [p.restant for p in resultat.points] == [0] * 10
    assert all(p.ideal == 0 and p.ecart == 0 for p in resultat.points)
    assert resultat.avertissements == ()


def test_burndown_sprint_sans_ticket_terminé_restant_egal_perimetre() -> None:
    tickets = [ticket("T-1", 4, "en_cours", "S1"), ticket("T-2", 2, "a_faire", "S1")]

    resultat = burndown(S1, tickets)

    assert resultat.perimetre == 6
    assert [p.restant for p in resultat.points] == [6] * 10
    assert resultat.points[-1].ideal == pytest.approx(0.0)


def test_burndown_sprint_sans_jour_ouvre_renvoie_pas_de_points() -> None:
    weekend = Sprint("W", date(2027, 1, 9), date(2027, 1, 10), None)
    tickets = [ticket("T-1", 3, "backlog", "W")]

    resultat = burndown(weekend, tickets)

    assert resultat.perimetre == 3
    assert resultat.points == ()


def test_burndown_ticket_termine_sans_date_fin_jamais_retire() -> None:
    tickets = [ticket("T-1", 5, "termine", "S1", None)]

    resultat = burndown(S1, tickets)

    assert [p.restant for p in resultat.points] == [5] * 10
    assert resultat.avertissements == ("T-1 : terminé sans date_fin, jamais retiré du restant",)


def test_burndown_ticket_termine_apres_fin_du_sprint_jamais_retire() -> None:
    tickets = [ticket("T-1", 5, "termine", "S1", date(2027, 1, 18))]

    resultat = burndown(S1, tickets)

    assert [p.restant for p in resultat.points] == [5] * 10
    assert resultat.avertissements == (
        "T-1 : terminé le 2027-01-18, après la fin du sprint, restant non réduit",
    )


def test_burndown_ticket_sans_estimation_compte_zero_avec_avertissement() -> None:
    tickets = [ticket("T-1", None, "backlog", "S1"), ticket("T-2", 3, "backlog", "S1")]

    resultat = burndown(S1, tickets)

    assert resultat.perimetre == 3
    assert resultat.avertissements == ("T-1 : sans estimation, compté 0 point",)


def test_burndown_ignore_les_tickets_d_autres_sprints() -> None:
    tickets = [ticket("T-1", 5, "backlog", "S2")]

    resultat = burndown(S1, tickets)

    assert resultat.perimetre == 0
