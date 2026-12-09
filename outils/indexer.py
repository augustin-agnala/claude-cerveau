#!/usr/bin/env python3
"""Régénère l'index de la mémoire (MEMORY.md, chargé par Claude Code à chaque session) et la liste
complète des notes dans chaque hub, à partir du frontmatter (name, description) des notes.

Conventions :
- une note par sujet, nommée `<préfixe>-<sujet>.md` ;
- un hub est une note dont le frontmatter contient `hub: true` ; les notes dont le nom commence
  par `<hub>-` lui sont rattachées ;
- les notes `feedback-*` et `profil-*` (consignes de l'utilisateur) ont leur propre section, car
  elles doivent être lues à chaque session ;
- dans un hub, seul le bloc entre les marqueurs est réécrit ; le texte écrit à la main est gardé.

MEMORY.md reste court (il est chargé en entier à chaque session) : une ligne par hub, une ligne
par consigne, le détail est dans les hubs.

Usage : CERVEAU_DIR=~/Cerveau indexer.py
"""
import os
import re

M = os.path.join(os.path.expanduser(os.environ.get("CERVEAU_DIR", "~/Cerveau")), "Memoire")
DEB = "<!-- index-auto: ne pas éditer, régénéré par outils/indexer.py -->"
FIN = "<!-- fin-index-auto -->"


def meta(path):
    with open(path, errors="replace") as f:
        s = f.read()
    m = re.match(r"---\n(.*?)\n---\n", s, re.S)
    fm = m.group(1) if m else ""

    def g(k):
        r = re.search(rf"^\s*{k}:\s*(.+)$", fm, re.M)
        return r.group(1).strip().strip('"').strip("'") if r else ""

    return {"desc": g("description"), "hub": g("hub").lower() == "true"}


def court(texte, n):
    return texte if len(texte) <= n else texte[:n - 3].rstrip() + "..."


def main():
    notes = {f[:-3]: meta(os.path.join(M, f))
             for f in sorted(os.listdir(M)) if f.endswith(".md") and f != "MEMORY.md"}
    hubs = sorted((n for n, v in notes.items() if v["hub"]), key=len, reverse=True)

    groupes = {h: [] for h in hubs}
    consignes, divers = [], []
    for n in notes:
        if n in groupes:
            continue
        if n.startswith(("feedback-", "profil-")):
            consignes.append(n)
            continue
        hub = next((h for h in hubs if n.lower().startswith(h.lower() + "-")), None)
        (groupes[hub] if hub else divers).append(n)

    # 1. Liste complète dans chaque hub, entre les marqueurs.
    for h, membres in groupes.items():
        p = os.path.join(M, h + ".md")
        with open(p) as f:
            s = f.read()
        s = re.sub(re.escape(DEB) + r".*?" + re.escape(FIN), "", s, flags=re.S).rstrip()
        bloc = [DEB, f"## Toutes les notes ({len(membres)})", ""]
        bloc += [f"- [[{x}]] : {court(notes[x]['desc'], 150)}" for x in sorted(membres)]
        bloc.append(FIN)
        with open(p, "w") as f:
            f.write(s + "\n\n" + "\n".join(bloc) + "\n")

    # 2. MEMORY.md, court.
    out = ["# Mémoire de Claude : index", "",
           "Fichier régénéré depuis les descriptions des notes (`outils/indexer.py`) : ne pas l'éditer, "
           "soigner plutôt la ligne `description` de chaque note.", ""]
    if consignes:
        out += ["## Consignes de l'utilisateur (à respecter)"]
        out += [f"- [{n}]({n}.md) : {court(notes[n]['desc'], 150)}" for n in sorted(consignes)]
        out.append("")
    if hubs:
        out += ["## Hubs (chacun liste toutes ses notes)"]
        out += [f"- [{h}]({h}.md) ({len(groupes[h])} note(s) rattachée(s)) : {court(notes[h]['desc'], 140)}" for h in sorted(hubs)]
        out.append("")
    if divers:
        out += ["## Divers"] + [f"- [{n}]({n}.md) : {court(notes[n]['desc'], 150)}" for n in sorted(divers)]
    with open(os.path.join(M, "MEMORY.md"), "w") as f:
        f.write("\n".join(out).rstrip() + "\n")
    print(f"{len(notes)} notes, {len(hubs)} hubs, MEMORY.md = {len(out)} lignes")


if __name__ == "__main__":
    main()
