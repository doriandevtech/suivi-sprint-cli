# CLAUDE.md — suivi-sprint-cli

Guide de travail pour Claude Code sur ce dépôt.

## Contexte du projet

Outil CLI en Python qui gère un backlog de tickets stocké en CSV. Il calcule :
- la **vélocité** : points terminés par sprint, et moyenne glissante ;
- le **burndown** d'un sprint : points restants jour par jour, avec ligne idéale.

Utilisateur principal : un·e développeur·se ou une personne qui pilote un sprint en local. Pas de serveur, pas de base de données, pas de réseau.

Données :
- `data/backlog.csv` : `id, titre, estimation, statut, sprint, assigne, date_fin`
- `data/sprints.csv` : `nom, debut, fin, capacite`
- Statuts : `backlog`, `a_faire`, `en_cours`, `termine`
- Dates au format ISO `AAAA-MM-JJ`.

Les fichiers de `data/` contiennent les données réelles de l'utilisateur. Ils sont exclus du dépôt (`.gitignore`) : ne jamais les versionner, ni les modifier, supprimer ou remplacer dans un test ou un refactoring. Les tests utilisent des fixtures dans `tests/`.

`exemples/` contient des CSV de démonstration **fictifs** (noms et tickets inventés), versionnés pour servir de référence aux lecteurs du dépôt. Un test vérifie qu'ils restent valides. Ne jamais y mettre de données réelles.

## Stack

- Python 3.11+ (3.12 utilisée pour le venv `.venv/`)
- Bibliothèque standard uniquement pour l'exécution (`csv`, `argparse`, `datetime`, `dataclasses`).
- `pytest` en dépendance de développement. Aucune autre dépendance sans accord explicite.
- Packaging : `pyproject.toml`, paquet dans `src/suivi_sprint/`.

## Architecture

- `modeles.py` : dataclasses `Ticket` et `Sprint`. Aucune I/O, importable partout.
- `csvutils.py` : lecture validée d'un CSV (en-tête, BOM), écriture atomique, conversions de dates et d'entiers, exception `ErreurDonnees`.
- `backlog.py` : lecture, validation et écriture de `backlog.csv`. Seule couche qui touche à ce fichier.
- `sprints.py` : lecture et validation de `sprints.csv`.
- `metrics.py` : `velocites`, `moyenne_glissante`, `jours_ouvres`, `burndown`. **Fonctions pures**, sans I/O, sans accès à l'horloge (la date du jour est un paramètre). Elles renvoient des résultats avec un champ `avertissements`.
  - Convention de signe du burndown : écart = `restant − idéal`, positif = retard.
  - `moyenne_glissante` lève `ValueError` si N ≤ 0 et renvoie `None` sans valeur.
- `cli.py` : sous-commandes argparse. Pas de logique métier, seulement appels aux modules ci-dessus et mise en forme. Seule couche qui écrit sur stdout/stderr et lit la date du jour (défaut de `--date`).
  - Option commune `--dossier` (défaut `data`) : dossier contenant `backlog.csv` et `sprints.csv`.
  - Codes de sortie : 0 succès, 1 erreur de données ou d'usage, 2 erreur d'argument.
  - Avertissements sur stderr, résultats sur stdout.
- `__main__.py` : point d'entrée `python -m suivi_sprint`. Le script `suivi-sprint` (pyproject) pointe vers `cli.point_entree`.

Ne pas faire dépendre `metrics.py` de `backlog.py` ou du système de fichiers.

## Conventions de code

- Code, docstrings, messages d'erreur et textes d'aide : **en français**. Les noms de colonnes CSV suivent le même choix.
- Style : PEP 8, formaté avec `ruff format` si disponible. Lignes ≤ 100 caractères.
- Typage : annotations de types sur toutes les fonctions publiques.
- Données : `dataclass` (ou `NamedTuple`) pour les tickets et les sprints. Pas de dictionnaires bruts qui circulent entre modules.
- Erreurs : une exception dédiée (`ErreurDonnees`) pour un CSV invalide, avec le fichier et le numéro de ligne dans le message. La CLI l'attrape et affiche un message propre, code de sortie 1.
- Pas de `print` dans les modules métier : seule la CLI écrit sur stdout.
- Pas de valeur codée en dur pour les chemins : les chemins de données passent par la configuration ou un argument.
- Écriture du CSV : écrire dans un fichier temporaire puis remplacer, pour ne pas corrompre `backlog.csv` en cas d'interruption.
- Dates : toujours `datetime.date`, jamais de chaîne comparée telle quelle.

## Cas limites à respecter

- Ticket sans `estimation` : compté 0 point et signalé dans la sortie (avertissement, pas erreur).
- Ticket `termine` sans `date_fin` : erreur de validation.
- Ticket `termine` dont `date_fin` est hors de la période du sprint : compté dans la vélocité du sprint auquel il est rattaché, signalé dans le burndown.
- Sprint sans ticket : vélocité 0, burndown avec total 0, pas de crash.
- Ligne CSV mal formée ou statut inconnu : erreur avec numéro de ligne.

## Commandes

Installation (une fois le `pyproject.toml` en place) :

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Tests :

```bash
pytest                 # tous les tests
pytest tests/test_metrics.py -q   # un fichier
pytest -k velocite     # filtrer par nom
```

Lancer la CLI :

```bash
python -m suivi_sprint --help
python -m suivi_sprint lister --sprint S1
python -m suivi_sprint velocite --n 3
python -m suivi_sprint burndown S1
```

Lint et format (si `ruff` est installé) :

```bash
ruff check src tests
ruff format src tests
```

## Tests

- Tout calcul de `metrics.py` a un test, y compris les cas limites ci-dessus.
- Les tests de `backlog.py` utilisent `tmp_path` de pytest, jamais `data/`.
- Un test de CLI vérifie le code de sortie et le message d'erreur, pas seulement l'absence de crash.
- Un bug corrigé s'accompagne d'un test qui échouait avant la correction.

## Règles de travail

- Avant de modifier un format de CSV, le signaler : il casse les données existantes. Prévoir une migration ou une lecture tolérante.
- Ne pas ajouter de dépendance sans demande.
- Ne pas committer sans demande explicite de l'utilisateur.

## Publier une version

Une version se publie par une PR dédiée, puis un tag annoté sur le commit fusionné.

1. Passer la version dans `pyproject.toml` et dans `src/suivi_sprint/__init__.py`. Le test `tests/test_version.py` échoue si les deux diffèrent.
2. Ajouter une section à `CHANGELOG.md` : `Ajouté`, `Changé`, `Corrigé`, avec une phrase par changement visible pour l'utilisateur. Signaler tout changement de format CSV.
3. Vérifier que la CI est verte, puis fusionner la PR.
4. Créer le tag annoté `vX.Y.Z` sur le commit fusionné, avec le même numéro de version que `pyproject.toml`, puis publier la release GitHub avec le contenu de la section `CHANGELOG.md`.

## Messages de commit

Format : `type(périmètre): description`, en français, à l'impératif, en minuscules, sans point final, 72 caractères maximum sur la première ligne.

Exemple : `feat(modele): validation et écriture atomique des CSV`

Types autorisés :
- `feat` : nouvelle fonctionnalité visible (commande, calcul)
- `fix` : correction d'un bug
- `test` : ajout ou modification de tests uniquement
- `refactor` : réorganisation sans changement de comportement
- `docs` : README, CLAUDE.md, commentaires
- `chore` : configuration, `.gitignore`, `pyproject.toml`, dépendances

Périmètres usuels : `modele` (backlog, sprints, csvutils), `metriques`, `cli`, `exemples`, `config`.

Un commit = un changement cohérent qui passe `pytest`. Le corps du message, s'il existe, explique le pourquoi, pas le quoi.

Chaque message de commit se termine par la ligne de co-auteur imposée par l'environnement de travail (`Co-Authored-By: ...`), séparée du corps par une ligne vide.
- Le scaffold Node.js initial (`package.json`, `src/index.js`, README Node) ne fait pas partie de la cible. Il ne doit pas être étendu. Sa suppression est à confirmer par l'utilisateur.

## État d'avancement

- [x] Étape 1 : modèle et chargement/validation des CSV
- [x] Étape 2 : calculs de `metrics.py`
- [x] Étape 3 : CLI (sous-commandes lister, ajouter, statut, assigner, velocite, burndown ; tests dans tests/test_cli.py)
- [x] Étape 4 : tests pytest (codes 0/1/2 de chaque sous-commande, dates mal formées, écriture atomique, garde-fou `tests/conftest.py` sur `exemples/` et `data/`)
- [x] Étape 5 : README d'utilisation
- [x] Étape 6 : audit de sécurité (injection de formule CSV, écriture durable `fsync`, CI GitHub Actions avec `pip-audit`, Dependabot)

Le nombre de tests n'est pas recopié ici : il change à chaque ajout. La suite complète se lance avec `pytest`.

Mettre cette liste à jour à chaque étape terminée.
