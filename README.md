# suivi-sprint-cli

Outil en ligne de commande pour suivre un backlog de tickets stocké en CSV, calculer la
vélocité de chaque sprint et tracer le burndown d'un sprint. Aucun serveur, aucune base de
données, aucun réseau : tout tient dans deux fichiers CSV.

Ce projet est l'étape 1 de l'auto-formation IA de son auteur : maîtriser Claude Code en profondeur (CLAUDE.md, sous-agents, hooks, commandes personnalisées, gestion du contexte), en le développant entièrement avec Claude Code.

## À quoi sert l'outil

Suivre le backlog d'une petite équipe ou d'un projet personnel depuis un terminal : qui fait
quoi, combien de points sont terminés par sprint, et si le sprint en cours est en avance ou en
retard. Les données restent dans deux fichiers CSV, lisibles dans un éditeur ou un tableur.

Ce qu'il ne fait pas : il n'a ni interface web, ni comptes utilisateurs, ni synchronisation, ni
historique des changements. Il ne crée pas les sprints (on édite `sprints.csv` à la main) et ne
supprime pas de ticket (on retire la ligne de `backlog.csv`). Pour plusieurs personnes qui
écrivent en même temps, un outil avec un serveur convient mieux.

## Installation

Prérequis : Python 3.11 ou plus.

```bash
git clone https://github.com/doriandevtech/suivi-sprint-cli.git
cd suivi-sprint-cli
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

L'installation en mode éditable (`-e`) installe la commande `suivi-sprint` et l'extra `dev`
(pytest). La bibliothèque standard suffit à l'exécution.

### Démarrage rapide

```bash
suivi-sprint lister --dossier exemples          # essayer sur les données fictives
mkdir -p data && cp -n exemples/*.csv data/     # -n : n'écrase pas vos fichiers existants
suivi-sprint lister                             # lit data/ par défaut
```

Remplacez ensuite le contenu de `data/` par vos tickets et vos sprints, en gardant la ligne
d'en-tête.

## Données

La CLI lit deux fichiers dans un dossier, `data/` par défaut (option `--dossier` pour un
autre emplacement).

**`backlog.csv`** : un ticket par ligne.

| Colonne | Contenu |
|---|---|
| `id` | identifiant unique, par exemple `T-1` |
| `titre` | libellé du ticket |
| `estimation` | points entiers, positifs ou nuls ; vide accepté (compté 0) |
| `statut` | `backlog`, `a_faire`, `en_cours` ou `termine` |
| `sprint` | nom du sprint de rattachement, vide si aucun |
| `assigne` | personne assignée, facultatif |
| `date_fin` | date `AAAA-MM-JJ`, obligatoire si `termine` |

**`sprints.csv`** : un sprint par ligne.

| Colonne | Contenu |
|---|---|
| `nom` | identifiant du sprint, par exemple `S1` |
| `debut`, `fin` | dates `AAAA-MM-JJ`, début avant ou égal à fin |
| `capacite` | points, facultatif |

Les fichiers sont en UTF-8 (avec ou sans BOM). Depuis Excel, choisir « CSV UTF-8 » à
l'enregistrement, et vérifier que le séparateur est la virgule. Les espaces en début et en fin
de valeur sont retirés. `titre` et `id` ne peuvent pas être vides, et un `id` est unique.

Le répertoire `data/` n'est pas versionné : il contient vos données réelles. Le répertoire
`exemples/` contient des données fictives, avec lesquelles vous pouvez essayer les commandes.

## Commandes

```text
suivi-sprint COMMANDE [--dossier DOSSIER] ...
```

| Commande | Rôle |
|---|---|
| `lister [--sprint S] [--statut X]` | affiche les tickets, filtrables par sprint (qui doit exister) et par statut |
| `ajouter TITRE [--id] [--estimation N] [--sprint S] [--assigne A] [--statut X] [--date D]` | ajoute un ticket ; l'identifiant par défaut est `T-N`, N étant le plus grand numéro existant + 1 |
| `statut ID STATUT [--date D]` | change le statut ; passer à `termine` pose la date de fin (aujourd'hui par défaut), la quitter l'efface |
| `assigner ID SPRINT` | rattache un ticket à un sprint existant |
| `assigner ID --retirer` | retire le ticket de son sprint (il redevient sans sprint) |
| `velocite [--n N] [--date D]` | vélocité de chaque sprint, et moyenne glissante sur les N derniers sprints terminés |
| `burndown SPRINT [--jours-feries D]` | restant jour par jour, ligne idéale et écart ; `--jours-feries` est répétable |

Les dates `--date` et `--jours-feries` sont au format `AAAA-MM-JJ`. `--date` ne sert qu'au statut
`termine` : avec un autre statut, la commande l'ignore et le signale.

**Convention de signe** : l'écart du burndown est `restant − idéal`. Un écart positif signifie
que le sprint est en retard, un écart négatif qu'il est en avance.

## Exemple de session

Les commandes suivantes travaillent sur `exemples/`. Elles ne modifient aucun fichier, sauf
`ajouter`, `statut` et `assigner`.

Lister les tickets d'un sprint :

```console
$ suivi-sprint lister --dossier exemples --sprint S1
ID      TITRE                                       PTS  STATUT    SPRINT  ASSIGNÉ
DEMO-1  Créer la page de connexion                  5    termine   S1      Alice
DEMO-2  Valider le formulaire d'inscription         3    termine   S1      Bob
DEMO-3  Envoyer l'e-mail de bienvenue               2    en_cours  S1      Alice
DEMO-4  Journaliser les erreurs d'authentification  3    a_faire   S1      Bob
```

Vélocité et moyenne glissante. `--date` fixe la date de référence : seuls les sprints finis
avant cette date entrent dans la moyenne. Sans cette option, c'est la date du jour.

```console
$ suivi-sprint velocite --dossier exemples --date 2027-02-01
SPRINT  DÉBUT       FIN         VÉLOCITÉ  ÉTAT
S1      2027-01-04  2027-01-15  8         terminé
S2      2027-01-18  2027-01-29  0         terminé

Moyenne glissante sur les 2 derniers sprints terminés : 4.0 pts
```

Burndown du sprint S1. Le périmètre est de 13 points, réparti sur 10 jours ouvrés.

```console
$ suivi-sprint burndown S1 --dossier exemples
JOUR        RESTANT  IDÉAL  ÉCART
2027-01-04  13       11.7   +1.3
2027-01-05  13       10.4   +2.6
2027-01-06  13       9.1    +3.9
2027-01-07  13       7.8    +5.2
2027-01-08  8        6.5    +1.5
2027-01-11  5        5.2    -0.2
2027-01-12  5        3.9    +1.1
2027-01-13  5        2.6    +2.4
2027-01-14  5        1.3    +3.7
2027-01-15  5        0.0    +5.0

Sprint S1 · périmètre : 13 pts. Écart = restant − idéal (positif = en retard).
```

Une erreur de données ou d'usage s'affiche sur stderr, avec le code de sortie 1 :

```console
$ suivi-sprint statut DEMO-9 termine --dossier exemples
erreur : ticket inconnu « DEMO-9 »
```

## Codes de sortie

| Code | Signification |
|---|---|
| `0` | succès |
| `1` | erreur de données ou d'usage : CSV invalide ou mal encodé, fichier absent ou inaccessible, ticket ou sprint inconnu, identifiant vide ou déjà pris, titre vide |
| `2` | erreur d'argument : option inconnue, valeur hors choix, date mal formée, `--n` non positif, `--estimation` négative, commande absente |

Les résultats vont sur la sortie standard. Les erreurs et les avertissements vont sur la
sortie d'erreur. Un avertissement n'interrompt pas la commande : par exemple, un ticket
sans estimation compte 0 point et un avertissement est affiché.

## Messages d'erreur fréquents

| Message | Que faire |
|---|---|
| `erreur : fichier introuvable : data/backlog.csv` | créer le fichier, ou indiquer le bon dossier avec `--dossier` |
| `erreur : backlog.csv : fichier non encodé en UTF-8` | réenregistrer le fichier en UTF-8 |
| `erreur : backlog.csv:1 : colonnes manquantes : …` | reprendre la ligne d'en-tête de `exemples/` |
| `erreur : backlog.csv:9 : …` | corriger la ligne indiquée (1 = en-tête) |
| `erreur : sprint inconnu « S9 » (sprints connus : S1, S2)` | ajouter le sprint dans `sprints.csv` ou corriger le nom |

Le chemin affiché est celui du fichier lu : il dépend de `--dossier`.

## Sécurité et confidentialité

- **Rien ne sort de la machine à l'exécution.** La CLI n'ouvre aucune connexion et n'a aucune
  dépendance hors bibliothèque standard. L'installation, elle, télécharge des paquets.
- **Les données sont en clair** dans les CSV. Leur protection dépend des droits du dossier. Les
  noms dans `assigne` sont des données personnelles : `data/` est ignoré par git, mais un autre
  dossier passé à `--dossier` ne l'est pas forcément.
- **Tableur** : la protection contre l'injection de formule ne vaut que pour ce que la CLI écrit
  dans `backlog.csv`. Un fichier édité à la main ou reçu d'un tiers, ainsi que `sprints.csv`,
  s'ouvrent sans cette protection.
- **Terminal** : les titres sont affichés tels quels. Un CSV d'origine inconnue peut contenir
  des séquences de contrôle.
- **Claude Code** : le dossier `.claude/` contient un hook qui exécute un script Python avant
  les commandes du terminal, pour protéger `master`. Relisez-le avant d'accepter de faire
  confiance au dépôt.
- Signaler une faille : voir [SECURITY.md](SECURITY.md).

## Tests

```bash
pytest
```

Les tests travaillent sur des copies dans un dossier temporaire. Un garde-fou
(`tests/conftest.py`) échoue si un test modifie `exemples/` ou crée `data/`.

Une CI GitHub Actions lance `ruff check`, `ruff format --check`, `pytest` et `pip-audit` sur Python 3.11, 3.12
et 3.13, à chaque pull request et à chaque push sur `master`.

## Dépannage

**macOS : `No module named suivi_sprint`, ou `suivi-sprint: command not found`.**
Après `pip install -e .`, macOS peut marquer le fichier `.pth` de l'installation éditable
comme « caché ». Python ignore alors ce fichier sans message d'erreur. Pour le vérifier, le
mot `hidden` apparaît dans la liste longue :

```bash
ls -lO .venv/lib/python3.12/site-packages/__editable__*.pth
```

Pour corriger, retirer le drapeau (adapter `python3.12` à la version de ton venv) :

```bash
chflags nohidden .venv/lib/python3.12/site-packages/__editable__*.pth
```

La cause exacte n'est pas identifiée : le drapeau peut revenir après une réinstallation.

## Versions

Les changements de chaque version sont listés dans [CHANGELOG.md](CHANGELOG.md).

## Limites connues

- Les jours ouvrés sont du lundi au vendredi. Les jours fériés se passent avec `--jours-feries`,
  il n'y a pas de calendrier intégré.
- Chaque commande relit et réécrit tout le fichier. C'est prévu pour quelques centaines ou
  milliers de tickets, pas davantage.
- Le burndown parcourt chaque jour ouvré du sprint : des dates aberrantes (plusieurs siècles)
  le rendent très lent.
- Un titre sur plusieurs lignes est accepté et dérègle l'affichage en tableau.
- Si `backlog.csv` est un lien symbolique, l'écriture le remplace par un fichier ordinaire.
- Un ticket `termine` sans `date_fin` est rejeté au chargement : c'est une erreur de données.
- Il n'y a pas de verrou entre processus : si deux commandes écrivent `backlog.csv` en même
  temps, la dernière écriture l'emporte. L'écriture reste atomique : un fichier ne peut
  jamais être à moitié écrit. Le contenu est aussi synchronisé sur disque (`fsync`) avant le
  remplacement, donc une coupure de courant pendant l'écriture ne vide pas le fichier.
- **Injection de formule CSV** : protégée à l'écriture. Dans `id`, `titre`, `sprint` et
  `assigne`, une valeur dont le premier caractère utile (espaces de tête ignorés) est `=`, `+`,
  `-`, `@` ou une apostrophe, ainsi qu'une valeur commençant par une tabulation ou un retour
  chariot, reçoit une apostrophe devant dans `backlog.csv`. Excel ou LibreOffice ne
  l'interprètent alors pas comme une formule. La CLI retire cette apostrophe à la lecture.
  Un tableur peut afficher l'apostrophe telle quelle : c'est un effet attendu de la protection.
  Un titre ordinaire commençant par une apostrophe suivie d'une lettre, comme `'texte`, n'est
  pas modifié.
