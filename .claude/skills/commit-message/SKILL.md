---
name: commit-message
description: Rédiger un message de commit pour suivi-sprint-cli, au format `type(périmètre): description` en français. À utiliser quand l'utilisateur demande un message de commit, ou avant de committer des modifications.
---

# Message de commit — suivi-sprint-cli

## Format de la première ligne

`type(périmètre): description`

- En français, à l'impératif, en minuscules, sans point final.
- 72 caractères maximum.
- Exemple : `feat(modele): validation et écriture atomique des CSV`

## Types autorisés

- `feat` : nouvelle fonctionnalité visible (commande, calcul)
- `fix` : correction d'un bug
- `test` : ajout ou modification de tests uniquement
- `refactor` : réorganisation sans changement de comportement
- `docs` : README, CLAUDE.md, commentaires
- `chore` : configuration, `.gitignore`, `pyproject.toml`, dépendances

## Périmètres

`modele` (backlog, sprints, csvutils), `metriques`, `cli`, `exemples`, `config`.

Si le changement touche plusieurs périmètres, choisis celui qui porte l'intention. Si rien ne convient, ne l'invente pas : demande.

## Corps du message

- Optionnel, séparé de la première ligne par une ligne vide.
- Explique le **pourquoi**, pas le **quoi** (le diff montre déjà le quoi).
- Termine par la ligne de co-auteur, séparée du reste par une ligne vide. Indique le modèle qui
  rédige réellement ce commit (ex. `Claude Sonnet 5.6`), jamais un nom recopié d'un ancien commit :

```
Co-Authored-By: Claude <nom et version du modèle> <noreply@anthropic.com>
```

## Avant de rédiger

1. `git status` et `git diff --staged` (ou `git diff` si rien n'est indexé) pour voir ce qui va être committé.
2. Vérifier qu'un seul changement cohérent est présent. Sinon, proposer de découper en plusieurs commits.
3. Vérifier qu'aucun fichier de `data/` n'est dans le diff (ils sont exclus du dépôt).
4. Lancer `./.venv/bin/python -m pytest -q` : un commit doit passer les tests.

## Ne pas committer sans demande

Rédiger le message ne déclenche pas le commit. Ne lance `git commit` que si l'utilisateur le demande explicitement.

## Exemple complet

```
feat(cli): permet de retirer un ticket de son sprint

Un ticket rattaché par erreur à un sprint ne pouvait être remis au
backlog : `assigner` exigeait toujours un nom de sprint. Le drapeau
`--retirer` lève ce blocage sans permettre de l'utiliser par accident.

Co-Authored-By: Claude <nom et version du modèle> <noreply@anthropic.com>
```
