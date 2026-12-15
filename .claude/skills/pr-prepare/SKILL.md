---
name: pr-prepare
description: Préparer une pull request pour suivi-sprint-cli : branche dédiée, vérification des tests, commits au format du projet, titre et description. À utiliser quand l'utilisateur demande d'ouvrir une PR, de préparer une PR ou de pousser une branche pour revue.
---

# Préparer une pull request — suivi-sprint-cli

Cible : `master`. Ne jamais pousser directement sur `master`.

## 1. Vérifier l'état local

```bash
git status
git branch --show-current
git log --oneline master..HEAD
```

- Si la branche courante est `master` : créer une branche avant tout (étape 2).
- Si `git status` montre des fichiers non voulus, les exclure. Ne jamais ajouter `data/`, `.venv/` ni de secrets.

## 2. Créer la branche

Nom : `type/sujet-court` en minuscules, avec les mêmes types que les commits (`feat`, `fix`, `test`, `refactor`, `docs`, `chore`).

```bash
git switch -c feat/nom-du-sujet
```

## 3. Tests

```bash
./.venv/bin/python -m pytest -q
```

Une PR ne s'ouvre pas si les tests échouent. Si `ModuleNotFoundError: No module named 'suivi_sprint'` apparaît avec `suivi-sprint`, voir la section « Dépannage » du README (drapeau `hidden` sur le `.pth` macOS). Les tests, eux, passent sans cette installation.

## 4. Commits

Utiliser le skill `commit-message` pour chaque commit. Un commit = un changement cohérent qui passe `pytest`.

Vérifier avant de pousser :

```bash
git log --format='%s' master..HEAD
```

Chaque première ligne doit respecter `type(périmètre): description`.

## 5. Pousser

```bash
git push -u origin HEAD
```

## 6. Ouvrir la PR

Titre : la première ligne du commit si la PR n'en contient qu'un, sinon un résumé du lot au même format.

Corps (modèle) :

```markdown
## Résumé

- Ce qui change, en une ligne par point.
- Le pourquoi, si ce n'est pas évident.

## Tests

- Nombre de tests et résultat de `pytest`.
- Nouveaux tests ajoutés, et ce qu'ils vérifient.

## Points d'attention

- Changement de format CSV (à signaler : il casse les données existantes).
- Changement d'interface (commande, option, code de sortie).
- Rien à signaler si ce n'est pas le cas.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

```bash
gh pr create --base master --head <branche> --title "<titre>" --body "<corps>"
```

## 7. Avant de créer la PR

Demander confirmation à l'utilisateur : pousser une branche et ouvrir une PR sont des actions visibles hors de la machine. Ne pas les faire sans son accord explicite.

## Règles du projet à rappeler dans la PR si elles sont concernées

- Modifier un format de CSV est un changement cassant : le signaler et prévoir une migration ou une lecture tolérante.
- Pas de nouvelle dépendance sans accord explicite.
- Un bug corrigé s'accompagne d'un test qui échouait avant la correction.
