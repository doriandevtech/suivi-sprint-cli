# Changelog

Toutes les modifications notables de ce projet sont listées ici.
Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).

## [0.2.1] - 2026-12-19

### Corrigé

- Injection de formule CSV : les valeurs `id`, `titre`, `sprint` et `assigne` qui commencent
  par `=`, `+`, `-`, `@` ou une apostrophe (espaces de tête ignorés), ou par une tabulation
  ou un retour chariot, reçoivent une apostrophe dans `backlog.csv`. Un tableur ne les lit
  plus comme formule. La CLI retire cette apostrophe à la lecture.
  **Changement de format** : ces valeurs portent désormais une apostrophe dans le fichier.
  Les anciens fichiers restent lisibles.
- Écriture durable : `backlog.csv` et `sprints.csv` sont synchronisés sur disque avant
  remplacement. Une coupure de courant pendant l'écriture ne vide plus le fichier.
- La version du paquet, `__version__`, était restée à `0.1.0` alors que `pyproject.toml`
  indiquait `0.2.0`. Un test empêche désormais cet écart.

### Ajouté

- CI GitHub Actions : `ruff check`, `pytest` et `pip-audit` sur Python 3.11, 3.12 et 3.13,
  à chaque pull request et à chaque push sur `master`.
- Dependabot : mises à jour hebdomadaires des dépendances pip et des actions GitHub.

## [0.2.0] - 2026-12-15

### Ajouté

- `assigner --retirer` : retire un ticket de son sprint.

## [0.1.0] - 2026-12-13

Premier jalon : gestion du backlog (lister, ajouter, statut, assigner), vélocité par sprint
avec moyenne glissante, burndown d'un sprint avec ligne idéale et écart, écriture atomique
des CSV.
