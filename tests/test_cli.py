import shutil
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from suivi_sprint.backlog import lire_backlog
from suivi_sprint.cli import main

EXEMPLES = Path(__file__).resolve().parent.parent / "exemples"


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """Copie des données de démonstration (2027) dans un dossier jetable."""
    for nom in ("backlog.csv", "sprints.csv"):
        shutil.copy(EXEMPLES / nom, tmp_path / nom)
    return tmp_path


def lancer(dossier: Path, *args: str) -> int:
    return main([*args, "--dossier", str(dossier)])


# --- Général ---------------------------------------------------------------


def test_sans_commande_quitte_avec_code_2(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main([])

    assert info.value.code == 2
    assert "une commande est attendue" in capsys.readouterr().err


def test_help_quitte_avec_code_0() -> None:
    with pytest.raises(SystemExit) as info:
        main(["--help"])

    assert info.value.code == 0


@pytest.mark.parametrize(
    "args",
    [
        # Argument manquant ou valeur hors choix
        ["lister", "--statut", "fini"],
        ["ajouter"],
        ["ajouter", "Titre", "--estimation", "abc"],
        ["statut", "DEMO-1"],
        ["statut", "DEMO-1", "fini"],
        ["assigner", "DEMO-1"],
        ["velocite", "--n", "0"],
        ["velocite", "--n", "abc"],
        ["burndown"],
        # Date mal formée
        ["ajouter", "Titre", "--date", "12/01/2027"],
        ["ajouter", "Titre", "--statut", "termine", "--date", "2027-13-01"],
        ["statut", "DEMO-1", "termine", "--date", "2027-02-30"],
        ["velocite", "--date", "demain"],
        ["burndown", "S1", "--jours-feries", "06/01/2027"],
    ],
)
def test_argument_invalide_quitte_avec_code_2(dossier: Path, args: list[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main([*args, "--dossier", str(dossier)])

    assert info.value.code == 2


def test_jours_feries_mal_formee_affiche_le_format_attendu(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        main(["burndown", "S1", "--jours-feries", "06/01/2027", "--dossier", str(dossier)])

    assert "date invalide « 06/01/2027 » (format AAAA-MM-JJ attendu)" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["lister"],
        ["ajouter", "Titre"],
        ["statut", "DEMO-4", "en_cours"],
        ["assigner", "DEMO-6", "S1"],
        ["velocite"],
        ["burndown", "S1"],
    ],
)
def test_chaque_sous_commande_renvoie_0_en_cas_de_succes(
    dossier: Path, args: list[str]
) -> None:
    assert lancer(dossier, *args) == 0


@pytest.mark.parametrize(
    "args",
    [
        ["lister"],
        ["ajouter", "Titre"],
        ["statut", "DEMO-1", "backlog"],
        ["assigner", "DEMO-1", "S1"],
        ["velocite"],
        ["burndown", "S1"],
    ],
)
def test_chaque_sous_commande_renvoie_1_si_fichier_absent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    code = lancer(tmp_path, *args)

    assert code == 1
    assert "fichier introuvable" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args, attendu",
    [
        (["statut", "X-9", "termine"], "ticket inconnu « X-9 »"),
        (["assigner", "X-9", "S1"], "ticket inconnu « X-9 »"),
        (["assigner", "DEMO-1", "S9"], "sprint inconnu « S9 »"),
        (["ajouter", "Titre", "--sprint", "S9"], "sprint inconnu « S9 »"),
        (["ajouter", "Titre", "--id", "DEMO-1"], "existe déjà"),
        (["burndown", "S9"], "sprint inconnu « S9 »"),
    ],
)
def test_erreurs_metier_renvoient_1_avec_message(
    dossier: Path, capsys: pytest.CaptureFixture[str], args: list[str], attendu: str
) -> None:
    code = lancer(dossier, *args)

    assert code == 1
    assert attendu in capsys.readouterr().err


def test_fichier_introuvable(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = lancer(tmp_path / "absent", "lister")

    assert code == 1
    assert "fichier introuvable" in capsys.readouterr().err


def test_csv_invalide_affiche_fichier_et_ligne(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (dossier / "backlog.csv").write_text(
        "id,titre,estimation,statut,sprint,assigne,date_fin\n"
        "T-1,Login,3,fini,,,\n",
        encoding="utf-8",
    )

    code = lancer(dossier, "lister")

    assert code == 1
    erreur = capsys.readouterr().err
    assert "backlog.csv:2" in erreur
    assert "statut inconnu" in erreur


# --- lister ----------------------------------------------------------------


def test_lister_affiche_tous_les_tickets(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert lancer(dossier, "lister") == 0

    sortie = capsys.readouterr().out
    assert "DEMO-1" in sortie
    assert "DEMO-7" in sortie


def test_lister_filtre_par_sprint(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lancer(dossier, "lister", "--sprint", "S2")

    sortie = capsys.readouterr().out
    assert "DEMO-5" in sortie
    assert "DEMO-1" not in sortie


def test_lister_filtre_par_statut(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lancer(dossier, "lister", "--statut", "termine")

    sortie = capsys.readouterr().out
    assert "DEMO-1" in sortie
    assert "DEMO-3" not in sortie


def test_lister_sans_resultat(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lancer(dossier, "lister", "--sprint", "S2", "--statut", "termine")

    assert "Aucun ticket." in capsys.readouterr().out


# --- ajouter ---------------------------------------------------------------


def test_ajouter_cree_un_ticket_avec_identifiant_suivant(dossier: Path) -> None:
    code = lancer(dossier, "ajouter", "Nouveau ticket", "--estimation", "2")

    assert code == 0
    ajoute = lire_backlog(dossier / "backlog.csv")[-1]
    assert ajoute.id == "T-1"
    assert ajoute.titre == "Nouveau ticket"
    assert ajoute.estimation == 2
    assert ajoute.statut == "backlog"


def test_ajouter_identifiant_suit_le_plus_grand_T_N(dossier: Path) -> None:
    lancer(dossier, "ajouter", "Premier")
    lancer(dossier, "ajouter", "Deuxième")

    ids = [t.id for t in lire_backlog(dossier / "backlog.csv")]
    assert ids[-2:] == ["T-1", "T-2"]


def test_ajouter_refuse_un_identifiant_existant(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    avant = (dossier / "backlog.csv").read_bytes()

    code = lancer(dossier, "ajouter", "Doublon", "--id", "DEMO-1")

    assert code == 1
    assert "existe déjà" in capsys.readouterr().err
    assert (dossier / "backlog.csv").read_bytes() == avant


def test_ajouter_sprint_inconnu_ne_modifie_pas_le_fichier(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    avant = (dossier / "backlog.csv").read_bytes()

    code = lancer(dossier, "ajouter", "Ticket", "--sprint", "S9")

    assert code == 1
    assert "sprint inconnu « S9 »" in capsys.readouterr().err
    assert (dossier / "backlog.csv").read_bytes() == avant


def test_ajouter_termine_prend_la_date_fournie(dossier: Path) -> None:
    lancer(dossier, "ajouter", "Déjà fait", "--statut", "termine", "--date", "2027-01-12")

    ajoute = lire_backlog(dossier / "backlog.csv")[-1]
    assert ajoute.statut == "termine"
    assert ajoute.date_fin == date(2027, 1, 12)


# --- statut ----------------------------------------------------------------


def test_statut_termine_pose_la_date_fournie(dossier: Path) -> None:
    code = lancer(dossier, "statut", "DEMO-4", "termine", "--date", "2027-01-13")

    assert code == 0
    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-4")
    assert ticket.statut == "termine"
    assert ticket.date_fin == date(2027, 1, 13)


def test_statut_termine_puis_quitter_efface_la_date(dossier: Path) -> None:
    lancer(dossier, "statut", "DEMO-4", "termine", "--date", "2027-01-13")
    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-4")
    assert ticket.date_fin == date(2027, 1, 13)

    lancer(dossier, "statut", "DEMO-4", "en_cours")

    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-4")
    assert ticket.statut == "en_cours"
    assert ticket.date_fin is None


def test_statut_quitter_termine_efface_la_date_fin(dossier: Path) -> None:
    lancer(dossier, "statut", "DEMO-1", "en_cours")

    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-1")
    assert ticket.statut == "en_cours"
    assert ticket.date_fin is None


def test_statut_termine_deja_termine_garde_sa_date(dossier: Path) -> None:
    lancer(dossier, "statut", "DEMO-1", "termine")

    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-1")
    assert ticket.date_fin == date(2027, 1, 8)


def test_statut_ticket_inconnu(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = lancer(dossier, "statut", "X-99", "termine")

    assert code == 1
    assert "ticket inconnu « X-99 »" in capsys.readouterr().err


# --- assigner --------------------------------------------------------------


def test_assigner_rattache_le_ticket(dossier: Path) -> None:
    code = lancer(dossier, "assigner", "DEMO-6", "S2")

    assert code == 0
    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-6")
    assert ticket.sprint == "S2"


def test_assigner_sprint_inconnu_refuse(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = lancer(dossier, "assigner", "DEMO-6", "S9")

    assert code == 1
    assert "sprint inconnu" in capsys.readouterr().err


def test_assigner_retirer_vide_le_sprint(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = lancer(dossier, "assigner", "DEMO-1", "--retirer")

    assert code == 0
    assert "retiré de son sprint" in capsys.readouterr().out
    ticket = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-1")
    assert ticket.sprint is None


def test_assigner_retirer_ne_touche_pas_aux_autres_champs(dossier: Path) -> None:
    avant = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-1")

    lancer(dossier, "assigner", "DEMO-1", "--retirer")

    apres = next(t for t in lire_backlog(dossier / "backlog.csv") if t.id == "DEMO-1")
    assert replace(apres, sprint=avant.sprint) == avant


@pytest.mark.parametrize(
    "args",
    [
        ["assigner", "DEMO-1", "S1", "--retirer"],
        ["assigner", "DEMO-1", "--retirer", "S1"],
    ],
)
def test_assigner_sprint_et_retirer_ensemble_quitte_avec_code_2(
    dossier: Path, args: list[str]
) -> None:
    with pytest.raises(SystemExit) as info:
        main([*args, "--dossier", str(dossier)])

    assert info.value.code == 2


def test_assigner_retirer_sur_ticket_inconnu_renvoie_1(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = lancer(dossier, "assigner", "X-9", "--retirer")

    assert code == 1
    assert "ticket inconnu « X-9 »" in capsys.readouterr().err


# --- velocite --------------------------------------------------------------


def test_velocite_valeurs_de_l_exemple(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = lancer(dossier, "velocite", "--date", "2027-02-01")

    assert code == 0
    sortie = capsys.readouterr().out
    assert "S1" in sortie and "8" in sortie
    assert "Moyenne glissante sur les 2 derniers sprints terminés : 4.0 pts" in sortie


def test_velocite_ne_compte_que_les_sprints_termines(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Au 20 janvier, S1 est fini mais pas S2 : la moyenne ne porte que sur S1.
    lancer(dossier, "velocite", "--date", "2027-01-20")

    assert "sur les 1 derniers sprints terminés : 8.0 pts" in capsys.readouterr().out


def test_velocite_sans_sprint_termine(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lancer(dossier, "velocite", "--date", "2027-01-01")

    sortie = capsys.readouterr().out
    assert "Moyenne indisponible : aucun sprint terminé." in sortie


def test_velocite_etat_des_sprints(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lancer(dossier, "velocite", "--date", "2027-01-20")

    sortie = capsys.readouterr().out
    lignes = {
        ligne.split()[0]: ligne
        for ligne in sortie.splitlines()
        if ligne.startswith(("S1 ", "S2 "))
    }
    assert "terminé" in lignes["S1"]
    assert "en cours" in lignes["S2"]


def test_velocite_refuse_ticket_termine_sans_date_a_la_lecture(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Le chargeur rejette ce cas (règle de l'étape 1) : l'avertissement de
    # metrics.py n'est donc jamais atteint depuis la CLI.
    (dossier / "backlog.csv").write_text(
        "id,titre,estimation,statut,sprint,assigne,date_fin\n"
        "T-1,Login,5,termine,S1,,\n",
        encoding="utf-8",
    )

    code = lancer(dossier, "velocite", "--date", "2027-02-01")

    assert code == 1
    erreur = capsys.readouterr().err
    assert "backlog.csv:2" in erreur
    assert "ticket T-1 terminé sans date_fin" in erreur


# --- burndown --------------------------------------------------------------


def test_burndown_affiche_la_courbe_de_l_exemple(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = lancer(dossier, "burndown", "S1")

    assert code == 0
    sortie = capsys.readouterr().out
    assert "2027-01-08" in sortie
    assert "+1.5" in sortie  # retard au 8 janvier : restant 8, idéal 6.5
    assert "-0.2" in sortie  # avance au 11 janvier : restant 5, idéal 5.2
    assert "périmètre : 13 pts" in sortie
    assert "positif = en retard" in sortie


def test_burndown_jours_feries_retire_un_jour(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lancer(dossier, "burndown", "S1", "--jours-feries", "2027-01-06")

    sortie = capsys.readouterr().out
    lignes_jours = [ligne for ligne in sortie.splitlines() if ligne.startswith("2027-")]
    assert len(lignes_jours) == 9
    assert not any(ligne.startswith("2027-01-06") for ligne in lignes_jours)


def test_burndown_jours_feries_repetable_sans_accumulation(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Deux appels successifs : le second ne doit pas hériter des jours du premier.
    lancer(dossier, "burndown", "S1", "--jours-feries", "2027-01-06")
    capsys.readouterr()
    lancer(dossier, "burndown", "S1")

    sortie = capsys.readouterr().out
    lignes_jours = [ligne for ligne in sortie.splitlines() if ligne.startswith("2027-")]
    assert len(lignes_jours) == 10


def test_burndown_sprint_inconnu(dossier: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = lancer(dossier, "burndown", "S9")

    assert code == 1
    assert "sprint inconnu « S9 » (sprints connus : S1, S2)" in capsys.readouterr().err


def test_burndown_sprint_sans_jour_ouvre(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (dossier / "sprints.csv").write_text(
        "nom,debut,fin,capacite\nW,2027-01-09,2027-01-10,\n", encoding="utf-8"
    )

    code = lancer(dossier, "burndown", "W")

    assert code == 0
    assert "aucun jour ouvré" in capsys.readouterr().out


def test_burndown_refuse_ticket_termine_sans_date_a_la_lecture(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (dossier / "backlog.csv").write_text(
        "id,titre,estimation,statut,sprint,assigne,date_fin\n"
        "T-1,Login,5,termine,S1,,\n",
        encoding="utf-8",
    )

    code = lancer(dossier, "burndown", "S1")

    assert code == 1
    assert "ticket T-1 terminé sans date_fin" in capsys.readouterr().err


def test_burndown_avertit_pour_ticket_termine_hors_sprint(
    dossier: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (dossier / "backlog.csv").write_text(
        "id,titre,estimation,statut,sprint,assigne,date_fin\n"
        "T-1,Login,5,termine,S1,,2027-01-18\n",
        encoding="utf-8",
    )

    code = lancer(dossier, "burndown", "S1")

    assert code == 0
    captures = capsys.readouterr()
    assert "avertissement : T-1 : terminé le 2027-01-18, après la fin du sprint" in captures.err
    assert "2027-01-15  5" in captures.out
