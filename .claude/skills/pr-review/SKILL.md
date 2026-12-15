---
name: pr-review
description: Faire la revue d'une pull request ou de modifications en cours sur suivi-sprint-cli, en français, par ordre de gravité (intégrité des données CSV, calculs, codes de sortie, tests, conventions). À utiliser quand l'utilisateur demande de relire, reviewer ou vérifier une PR ou un diff avant fusion.
---

# Revue de PR — suivi-sprint-cli

## 1. Récupérer le diff

- PR existante : `gh pr view <numéro>` puis `gh pr diff <numéro>`.
- Modifications locales : `git diff master...HEAD` (ou `git diff` si rien n'est commité).
- Lire les fichiers complets autour des changements, pas seulement le diff.

## 2. Ordre de priorité

Classer chaque constat dans un de ces niveaux, du plus grave au plus léger.

### a. Intégrité des données

- Une écriture de `backlog.csv` ou `sprints.csv` passe-t-elle par l'écriture atomique (fichier temporaire puis remplacement) ? Une écriture directe peut corrompre les données.
- Le code touche-t-il à `data/` ? Ce dossier contient les données réelles de l'utilisateur : aucun test, aucun script ne doit le lire, l'écrire ou le supprimer.
- Un changement de format CSV (colonnes, ordre, valeurs acceptées) casse les données existantes : il doit être signalé et accompagné d'une lecture tolérante ou d'une migration.
- `exemples/` ne doit contenir que des données fictives.

### b. Calculs (`metrics.py`)

- Les fonctions restent pures : pas d'I/O, pas de lecture de l'horloge (la date du jour est un paramètre), pas d'import de `backlog.py` ni du système de fichiers.
- Convention du burndown : écart = `restant − idéal`, positif = en retard. Vérifier le signe dans tout changement.
- Cas limites à vérifier :
  - ticket sans `estimation` : compté 0 et signalé par un avertissement, pas une erreur ;
  - ticket `termine` sans `date_fin` : erreur de validation ;
  - sprint sans ticket : vélocité 0, burndown à total 0, pas de crash ;
  - `moyenne_glissante` avec N ≤ 0 : `ValueError`.
- Les dates sont des `datetime.date`, jamais des chaînes comparées directement.

### c. Interface CLI (`cli.py`)

- Codes de sortie : 0 succès, 1 erreur de données ou d'usage, 2 erreur d'argument.
- Aucun `print` dans les modules métier : seule la CLI écrit sur stdout/stderr.
- Avertissements sur stderr, résultats sur stdout.
- Le changement d'une option ou d'une sous-commande est-il reflété dans le README (tableau des commandes) ?

### d. Tests

- Tout calcul nouveau ou modifié a un test, y compris les cas limites.
- Un bug corrigé a un test qui échouait avant la correction.
- Les tests de `backlog.py` et de la CLI utilisent `tmp_path` ou une copie des fixtures, jamais `data/`.
- Un test de CLI vérifie le code de sortie et le message, pas seulement l'absence de crash.
- Lancer `./.venv/bin/python -m pytest -q` et noter le résultat.

### e. Conventions

- Code, docstrings, messages et aide en français.
- Annotations de types sur les fonctions publiques.
- Lignes ≤ 100 caractères.
- Aucune dépendance ajoutée sans accord (`dependencies = []` dans `pyproject.toml`).
- Chemins de données passés en argument ou via `--dossier`, jamais codés en dur.
- Titre de PR et messages de commit au format `type(périmètre): description`.

## 3. Format du rapport

Répondre en français, dans cet ordre :

1. **Verdict** : approuver, demander des modifications, ou bloquer (une seule phrase).
2. **Constats** : une liste par niveau (a à e), du plus grave au plus léger. Pour chaque constat : fichier et ligne (`src/suivi_sprint/cli.py:42`), ce qui ne va pas, et pourquoi c'est un problème.
3. **Vérifications faites** : tests lancés et résultat, fichiers relus.
4. **Ce qui n'a pas été vérifié** : par exemple une fonctionnalité qu'on n'a pas pu exécuter.

Ne pas signaler de style qui n'est pas dans les conventions ci-dessus. Ne pas proposer de refactoring qui ne corrige pas un défaut.

## 4. Publier la revue

Ne poster de commentaire sur la PR (`gh pr review`, `gh pr comment`) que si l'utilisateur le demande.
