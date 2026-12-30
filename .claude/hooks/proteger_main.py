#!/usr/bin/env python3
"""Hook PreToolUse (matcher Bash) : protège la branche master de ce dépôt.

Bloque (code de sortie 2) avant exécution :
  - `git commit` quand la branche courante est master ;
  - `git push` qui vise master (y compris sa suppression, --all, --mirror) ;
  - tout push forcé (--force, -f, --force-with-lease, +refspec).

Les commandes cachées sont aussi analysées : `sh -c "…"`, `eval`, heredoc envoyé à un
shell, `source`, et le contenu des scripts shell lancés (`bash x.sh`, `./x.sh`).

C'est un garde-fou contre les erreurs, pas une barrière de sécurité. Ne sont pas
analysés : les scripts d'un autre langage (Python, Node…), un script créé par la même
ligne de commande, `curl … | sh`, `$(…)` entre guillemets, les alias et fonctions, un
dossier désigné par une variable (`git -C "$DOSSIER"`).
"""
import json, os, re, shlex, subprocess, sys

PROTEGEE = "master"
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
PREFIXES = {"if", "then", "elif", "else", "do", "while", "until", "!", "{", "}",
            "env", "command", "exec", "nohup", "time", "sudo", "nice"}
PROFONDEUR_MAX = 4  # scripts appelant des scripts


def git(dossier, *args):
    r = subprocess.run(["git", "-C", dossier, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def depot_commun(dossier):
    d = git(dossier, "rev-parse", "--git-common-dir")
    return os.path.realpath(os.path.join(dossier, d)) if d else ""


def sans_heredocs(commande):
    """Retire le contenu des heredocs (ex. messages de commit)."""
    lignes, fin = [], None
    for ligne in commande.split("\n"):
        if fin:
            if ligne.strip() == fin:
                fin = None
            continue
        m = re.search(r"(?<!<)<<-?\s*[\"']?(\w+)", ligne)
        # un heredoc envoyé à un shell est du code : on le garde pour l'analyser
        if m and not re.search(r"(^|[;&|]\s*)(sh|bash|zsh|dash|ksh)\b[^;&|]*<<", ligne):
            fin = m.group(1)
        lignes.append(ligne)
    return "\n".join(lignes)


def segments(commande):
    """Découpe la ligne de commande en commandes simples, guillemets respectés."""
    lex = shlex.shlex(sans_heredocs(commande).replace("\\\n", " "), posix=True, punctuation_chars=";&|()\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    courant = []
    for mot in lex:
        if mot and set(mot) <= set(";&|()\n"):
            if courant:
                yield courant
            courant = []
        else:
            courant.append(mot)
    if courant:
        yield courant


def lire_script(chemin, exiger_shell):
    """Contenu d'un script à analyser, ou None (absent, binaire, trop gros, autre langage)."""
    try:
        if not os.path.isfile(chemin) or os.path.getsize(chemin) > 200_000:
            return None
        with open(chemin, "rb") as f:
            brut = f.read()
    except OSError:
        return None
    if b"\0" in brut:
        return None
    texte = brut.decode("utf-8", errors="replace")
    if exiger_shell:  # exécution directe : se fier au shebang, sinon à l'extension
        premiere = texte.split("\n", 1)[0]
        if premiere.startswith("#!"):
            if not re.search(r"\b(sh|bash|zsh|dash|ksh)\b", premiere):
                return None
        elif not chemin.endswith(".sh"):
            return None
    return texte


def analyser_script(texte, dossier, projet, branches, profondeur):
    """Analyse un script : en bloc, ou ligne par ligne si le découpage échoue."""
    texte = "\n".join(l for l in texte.split("\n") if not l.lstrip().startswith("#"))
    try:
        list(segments(texte))
    except ValueError:  # ex. apostrophe dans un commentaire de fin de ligne
        for ligne in sans_heredocs(texte).split("\n"):
            try:
                raison = analyser(ligne, dossier, projet, branches, profondeur)
            except ValueError:
                raison = "ligne git impossible à analyser." \
                    if re.search(r"\bgit\b.*\b(commit|push)\b", ligne) else None
            if raison:
                return raison
        return None
    return analyser(texte, dossier, projet, branches, profondeur)


def commandes_cachees(mots, dossier):
    """(texte, origine) du code shell que ce segment va exécuter."""
    nom, args = os.path.basename(mots[0]), mots[1:]
    if nom in SHELLS:
        for i, a in enumerate(args):
            if re.match(r"^-[A-Za-z]*c[A-Za-z]*$", a):
                return (args[i + 1], "sh -c") if i + 1 < len(args) else None
        fichiers = [a.lstrip("<") for a in args if not a.startswith("-") and not a.startswith("<<") and a != "<"]
        if fichiers and fichiers[0]:
            texte = lire_script(os.path.join(dossier, os.path.expanduser(fichiers[0])), False)
            return (texte, fichiers[0]) if texte is not None else None
    elif nom == "eval":
        return " ".join(args), "eval"
    elif mots[0] in ("source", ".") and args:
        texte = lire_script(os.path.join(dossier, os.path.expanduser(args[0])), False)
        return (texte, args[0]) if texte is not None else None
    elif "/" in mots[0]:
        texte = lire_script(os.path.join(dossier, os.path.expanduser(mots[0])), True)
        return (texte, mots[0]) if texte is not None else None
    return None


def analyser(commande, depart, projet, branches=None, profondeur=0):
    """Renvoie la raison du blocage, ou None."""
    dossier = depart
    # branche simulée après un checkout/switch dans la même ligne ou le même script
    branches = {} if branches is None else branches
    for mots in segments(commande):
        while mots and (re.match(r"^\w+=", mots[0]) or mots[0] in PREFIXES):
            mots = mots[1:]
        if not mots:
            continue
        if mots[0] == "cd" and len(mots) > 1:
            dossier = os.path.join(dossier, os.path.expanduser(mots[1]))
            continue
        if os.path.basename(mots[0]) != "git":
            cache = commandes_cachees(mots, dossier)
            if cache and profondeur < PROFONDEUR_MAX:
                raison = analyser_script(cache[0], dossier, projet, branches, profondeur + 1)
                if raison:
                    return raison if raison.startswith("[") else f"[via {cache[1]}] {raison}"
            continue
        ici, i = dossier, 1
        while i < len(mots) and mots[i].startswith("-"):
            if mots[i] == "-C" and i + 1 < len(mots):
                ici = os.path.join(ici, os.path.expanduser(mots[i + 1]))
                i += 2
            else:
                i += 2 if mots[i] == "-c" else 1
        if i >= len(mots) or depot_commun(ici) != depot_commun(projet):
            continue
        action, args = mots[i], mots[i + 1:]
        cle = os.path.realpath(ici)
        branche = branches.get(cle) or git(ici, "symbolic-ref", "--short", "HEAD")
        positionnels = [a for a in args if not a.startswith("-")]

        if action in ("checkout", "switch") and "--" not in args:
            creation = [args[j + 1] for j, a in enumerate(args[:-1]) if a in ("-b", "-B", "-c", "-C")]
            if creation:
                branches[cle] = creation[0]
            elif positionnels and git(ici, "rev-parse", "--verify", "--quiet", "refs/heads/" + positionnels[0]):
                branches[cle] = positionnels[0]

        elif action == "commit" and branche == PROTEGEE and "--dry-run" not in args:
            return "commit direct sur master interdit : créer d'abord une branche (git checkout -b <type>/<nom>)."

        elif action == "push":
            refspecs = positionnels[1:]  # le premier positionnel est le dépôt distant
            if any(a.startswith("--force") or re.match(r"^-[A-Za-z]*f", a) for a in args) \
                    or any(r.startswith("+") for r in refspecs):
                return "push forcé interdit : il réécrit l'historique distant."
            if "--all" in args or "--mirror" in args:
                return "push --all / --mirror interdit : il pousse aussi master."
            cibles = [r.split(":")[-1] for r in refspecs]
            cibles = [branche if c == "HEAD" else c.replace("refs/heads/", "", 1) for c in cibles]
            if PROTEGEE in cibles or (not refspecs and branche == PROTEGEE):
                return "push vers master interdit : pousser une branche et passer par une Pull Request."
    return None


def main():
    try:
        entree = json.load(sys.stdin)
        commande = entree.get("tool_input", {}).get("command", "")
    except Exception:
        return 0
    depart = entree.get("cwd") or os.getcwd()
    projet = os.environ.get("CLAUDE_PROJECT_DIR") or depart
    try:
        raison = analyser(commande, depart, projet)
    except ValueError:  # ligne impossible à analyser : bloquer seulement si elle commite ou pousse
        raison = "commande git impossible à analyser : la simplifier." \
            if re.search(r"\bgit\b.*\b(commit|push)\b", commande) else None
    if raison:
        print(f"Protection de master : {raison}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
