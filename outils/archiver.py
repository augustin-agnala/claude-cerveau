#!/usr/bin/env python3
"""Archiveur du Cerveau : convertit les transcriptions Claude Code (.jsonl) en notes Markdown
lisibles dans <coffre>/Archives, et garde une copie brute complète dans <coffre>/.brut.

Usage :
  archiver.py --hook             lit le JSON du hook sur stdin, archive la session en arrière-plan
  archiver.py --scan DOSSIER...  archive toutes les sessions trouvées (dédoublonnées par id)
  archiver.py --index            régénère seulement 00-Index/Sessions recentes.md
  archiver.py FICHIER.jsonl...   archive des fichiers précis

Configuration (variables d'environnement) :
  CERVEAU_DIR       racine du coffre (défaut : ~/Cerveau)
  CERVEAU_MACHINES  correspondance préfixe de dossier -> nom de machine,
                    ex. "/home/ops=machine-a,/home/admin=machine-b"
  CERVEAU_ALIAS     regroupement de projets, ex. "app-web=app,app-docs=app"
  CERVEAU_CACHE     état du scan et verrous (défaut : ~/.cache/cerveau)
"""
import datetime
import fcntl
import glob
import json
import os
import re
import shutil
import sys

CERVEAU = os.path.expanduser(os.environ.get("CERVEAU_DIR", "~/Cerveau"))
ARCH = os.path.join(CERVEAU, "Archives")
BRUT = os.path.join(CERVEAU, ".brut")
CACHE = os.path.expanduser(os.environ.get("CERVEAU_CACHE", "~/.cache/cerveau"))
MAX_RESULT = 2500   # caractères gardés par résultat d'outil dans le Markdown (le brut garde tout)
MAX_INPUT = 1500


def _paires(var):
    out = {}
    for x in os.environ.get(var, "").split(","):
        if "=" in x:
            k, v = x.split("=", 1)
            out[k.strip()] = v.strip()
    return out


MACHINES = _paires("CERVEAU_MACHINES")
ALIAS = _paires("CERVEAU_ALIAS")
SYS_RE = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def machine_de(cwd):
    """Nom de la machine d'après le dossier de travail de la session."""
    for prefixe, nom in sorted(MACHINES.items(), key=lambda kv: -len(kv[0])):
        if cwd and cwd.startswith(prefixe):
            return nom
    return "inconnue"


def projet_de(cwd):
    """Projet = premier dossier sous le dossier personnel (ou sous ~/wt/ pour les worktrees)."""
    if not cwd:
        return "general"
    p = cwd.split("/.claude/")[0]
    parts = [x for x in p.split("/") if x]
    if len(parts) <= 2:          # /home/<user> : session sans projet
        return "general"
    nom = parts[-1] if parts[2] == "wt" else parts[2]
    return ALIAS.get(nom, nom)


def slug(s, n=60):
    s = re.sub(r"[\\/:*?\"<>|#^\[\]\n\r\t]+", " ", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:n].rstrip(" .") or "session"


def heure(ts):
    try:
        return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except (ValueError, AttributeError):
        return None


def tronque(s, n):
    s = s if isinstance(s, str) else json.dumps(s, ensure_ascii=False, indent=1)
    if len(s) <= n:
        return s
    return s[:n] + f"\n... [{len(s) - n} caractères de plus dans la copie brute]"


def callout(titre, texte, pli=True):
    lignes = texte.replace("\r", "").split("\n")
    return "\n".join([f"> [!example]{'-' if pli else ''} {titre}"] + ["> " + x for x in lignes])


def fence(texte, lang=""):
    texte = texte.replace("```", "ˋˋˋ")
    return f"```{lang}\n{texte}\n```"


def fmt_outil(b):
    nom = b.get("name", "?")
    inp = b.get("input") or {}
    if nom == "Bash":
        return f"**Outil Bash** : {inp.get('description', '')}\n" + fence(tronque(inp.get("command", ""), MAX_INPUT), "bash")
    if nom in ("Read", "NotebookRead"):
        return f"**Outil Read** `{inp.get('file_path', '')}`"
    if nom == "Write":
        return (f"**Outil Write** `{inp.get('file_path', '')}`\n"
                + callout("Contenu écrit", fence(tronque(inp.get("content", ""), MAX_INPUT))))
    if nom == "Edit":
        t = f"--- avant\n{inp.get('old_string', '')}\n+++ après\n{inp.get('new_string', '')}"
        return f"**Outil Edit** `{inp.get('file_path', '')}`\n" + callout("Modification", fence(tronque(t, MAX_INPUT), "diff"))
    if nom in ("Grep", "Glob"):
        return f"**Outil {nom}** `{inp.get('pattern', '')}` dans `{inp.get('path', '.')}`"
    if nom in ("Agent", "Task"):
        return (f"**Sous-agent** : {inp.get('description', '')}\n"
                + callout("Consigne", tronque(inp.get("prompt", ""), MAX_INPUT)))
    return f"**Outil {nom}**\n" + callout("Paramètres", fence(tronque(inp, 800), "json"))


def texte_resultat(c):
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        out = []
        for x in c:
            if isinstance(x, dict) and x.get("type") == "text":
                out.append(x.get("text", ""))
            elif isinstance(x, dict) and x.get("type") == "image":
                out.append("[image]")
        return "\n".join(out)
    return json.dumps(c, ensure_ascii=False)


def lire(path):
    lignes = []
    with open(path, errors="replace") as f:
        for ligne in f:
            try:
                lignes.append(json.loads(ligne))
            except json.JSONDecodeError:
                pass   # une ligne tronquée (session en cours d'écriture) ne bloque pas le reste
    return lignes


def convertir(path):
    sid = os.path.basename(path)[:-6]
    titre = cwd = debut = fin = premier = None
    corps = []
    nb_user = 0
    for d in lire(path):
        t = d.get("type")
        if t == "custom-title" and d.get("customTitle"):
            titre = d["customTitle"]
        if d.get("cwd") and not cwd:
            cwd = d["cwd"]
        ts = d.get("timestamp")
        h = heure(ts) if ts else None
        if h and t in ("user", "assistant"):
            debut = debut or h
            fin = h
        m = d.get("message")
        if t not in ("user", "assistant") or not isinstance(m, dict):
            continue
        c = m.get("content")
        blocs = [{"type": "text", "text": c}] if isinstance(c, str) else (c or [])
        hs = h.strftime("%H:%M") if h else ""
        for b in blocs:
            bt = b.get("type")
            if t == "user" and bt == "text":
                txt = SYS_RE.sub("", b.get("text", "")).strip()
                if not txt:
                    continue
                if txt.startswith("<command-"):
                    nm = re.search(r"<command-name>(.*?)</command-name>", txt, re.S)
                    ar = re.search(r"<command-args>(.*?)</command-args>", txt, re.S)
                    if not nm:
                        corps.append(callout(f"Système {hs}", tronque(txt, 800)))
                        continue
                    txt = (nm.group(1).strip() + " " + (ar.group(1).strip() if ar else "")).strip()
                elif d.get("isMeta") or txt.startswith("<local-command"):
                    corps.append(callout(f"Système {hs}", tronque(txt, 800)))
                    continue
                nb_user += 1
                premier = premier or txt
                corps.append(f"### Utilisateur, {hs}\n\n{txt}")
            elif t == "user" and bt == "tool_result":
                r = SYS_RE.sub("", texte_resultat(b.get("content"))).strip()
                if r:
                    corps.append(callout("Résultat" + (" (erreur)" if b.get("is_error") else ""), fence(tronque(r, MAX_RESULT))))
            elif t == "assistant" and bt == "text" and b.get("text", "").strip():
                corps.append(f"### Claude, {hs}\n\n{b['text'].strip()}")
            elif t == "assistant" and bt == "tool_use":
                corps.append(fmt_outil(b))
    if nb_user == 0:
        return None
    titre = titre or (premier or "session").split("\n")[0]
    return dict(sid=sid, titre=titre, cwd=cwd, debut=debut, fin=fin, corps=corps, nb_user=nb_user)


def ecrire(path, brut=True):
    s = convertir(path)
    if not s:
        return None
    machine, projet = machine_de(s["cwd"]), projet_de(s["cwd"])
    d = s["debut"] or datetime.datetime.fromtimestamp(os.path.getmtime(path)).astimezone()
    agent = s["sid"].startswith("agent-")
    dossier = os.path.join(ARCH, machine, d.strftime("%Y-%m"), *(["sous-agents"] if agent else []))
    os.makedirs(dossier, exist_ok=True)
    court = s["sid"] if agent else s["sid"][:8]
    # une session réarchivée remplace son ancienne note (le titre peut avoir changé)
    for vieux in glob.glob(os.path.join(ARCH, "**", f"*({glob.escape(court)}).md"), recursive=True):
        os.remove(vieux)
    nom = f"{d.strftime('%Y-%m-%d')} {slug(s['titre'])} ({court}).md"
    fin = s["fin"].strftime("%Y-%m-%d %H:%M") if s["fin"] else ""
    fin_lisible = s["fin"].strftime("%d/%m/%Y %H:%M") if s["fin"] else ""
    entete = [
        "---",
        f"session: {s['sid']}",
        f"machine: {machine}",
        f"projet: {projet}",
        f"debut: {d.strftime('%Y-%m-%d %H:%M')}",
        f"fin: {fin}",
        f"messages_utilisateur: {s['nb_user']}",
        f"titre: {json.dumps(s['titre'], ensure_ascii=False)}",
        f"tags: [{'archive, sous-agent' if agent else 'archive'}]",
        "---",
        "",
        f"# {s['titre']}",
        "",
        f"Machine : [[{machine}]] · Projet : [[{projet}]] · {d.strftime('%d/%m/%Y %H:%M')} → {fin_lisible}",
        "",
        "",
    ]
    with open(os.path.join(dossier, nom), "w") as f:
        f.write("\n".join(entete) + "\n\n".join(s["corps"]) + "\n")
    if brut:   # copie brute complète, jamais réduite
        bd = os.path.join(BRUT, machine, projet)
        os.makedirs(bd, exist_ok=True)
        dst = os.path.join(bd, os.path.basename(path))
        if os.path.abspath(dst) != os.path.abspath(path) and (
                not os.path.exists(dst) or os.path.getsize(path) >= os.path.getsize(dst)):
            shutil.copy2(path, dst)
    return os.path.relpath(os.path.join(dossier, nom), CERVEAU)


def index_recent(n=25):
    """Régénère 00-Index/Sessions recentes.md à partir des en-têtes des archives."""
    rows = []
    for f in glob.glob(os.path.join(ARCH, "*", "*", "*.md")):
        meta = {}
        with open(f, errors="replace") as fh:
            if fh.readline().strip() != "---":
                continue
            for ligne in fh:
                if ligne.strip() == "---":
                    break
                if ":" in ligne:
                    k, v = ligne.split(":", 1)
                    meta[k.strip()] = v.strip()
        rows.append((meta.get("fin") or meta.get("debut", ""), meta, os.path.relpath(f, CERVEAU)[:-3]))
    rows.sort(key=lambda r: r[0], reverse=True)
    out = ["# Sessions récentes", "", "_Généré par outils/archiver.py, ne pas éditer._", ""]
    for fin, meta, rel in rows[:n]:
        try:
            t = json.loads(meta.get("titre", '"?"'))
        except json.JSONDecodeError:
            t = meta.get("titre", "?")
        out.append(f"- {fin} · {meta.get('machine', '?')} · {meta.get('projet', '?')} · [[{rel}|{slug(t, 80)}]]")
    out += ["", f"Total : {len(rows)} sessions archivées."]
    os.makedirs(os.path.join(CERVEAU, "00-Index"), exist_ok=True)
    with open(os.path.join(CERVEAU, "00-Index", "Sessions recentes.md"), "w") as f:
        f.write("\n".join(out) + "\n")


def scan(dossiers):
    """Archive tout ce qui a changé depuis le dernier passage (taille + date de modification)."""
    meilleurs = {}
    for dos in dossiers:
        for f in glob.glob(os.path.join(os.path.expanduser(dos), "**", "*.jsonl"), recursive=True):
            sid = os.path.basename(f)[:-6]
            if sid not in meilleurs or os.path.getsize(f) > os.path.getsize(meilleurs[sid]):
                meilleurs[sid] = f   # même session vue deux fois : on garde la plus complète
    etat_f = os.path.join(CACHE, "etat-scan.json")
    try:
        with open(etat_f) as fh:
            etat = json.load(fh)
    except (OSError, json.JSONDecodeError):
        etat = {}
    ok = vus = 0
    for f in sorted(meilleurs.values()):
        st = os.stat(f)
        cle = os.path.basename(f)
        if etat.get(cle) == [st.st_size, int(st.st_mtime)] and "--tout" not in sys.argv:
            vus += 1
            continue
        try:
            if ecrire(f):
                ok += 1
            etat[cle] = [st.st_size, int(st.st_mtime)]
        except Exception as e:  # noqa: BLE001 : une session illisible ne bloque pas les autres
            print(f"ERREUR {f}: {e}", file=sys.stderr)
    os.makedirs(CACHE, exist_ok=True)
    with open(etat_f, "w") as fh:
        json.dump(etat, fh)
    index_recent()
    print(f"{ok} sessions (ré)archivées, {vus} inchangées, {len(meilleurs)} au total")


def hook():
    """Appelé par les hooks Stop, PreCompact et SessionEnd. Ne doit jamais ralentir Claude."""
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    tp = data.get("transcript_path")
    if not tp or not os.path.exists(tp) or not os.path.isdir(ARCH):
        return   # coffre absent (montage coupé) : on n'écrit rien
    os.makedirs(CACHE, exist_ok=True)
    marque = os.path.join(CACHE, "hook-" + os.path.basename(tp))
    urgent = data.get("hook_event_name") in ("PreCompact", "SessionEnd")
    # au plus une fois toutes les 90 s par session, sauf compaction ou fin de session
    if not urgent and os.path.exists(marque) and datetime.datetime.now().timestamp() - os.path.getmtime(marque) < 90:
        return
    open(marque, "w").close()
    if os.fork() != 0:   # détaché en arrière-plan
        return
    os.setsid()
    with open(os.path.join(CACHE, os.path.basename(tp) + ".lock"), "w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os._exit(0)   # un autre passage archive déjà cette session
        try:
            ecrire(tp, brut=False)   # la copie brute est faite par le rattrapage périodique
            index_recent()
        except Exception as e:  # noqa: BLE001
            with open(os.path.join(CACHE, "erreurs.log"), "a") as el:
                el.write(f"{datetime.datetime.now()} {tp}: {e}\n")
    os._exit(0)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--hook"]:
        hook()
    elif a[:1] == ["--scan"]:
        scan([x for x in a[1:] if not x.startswith("--")])
    elif a[:1] == ["--index"]:
        index_recent()
    else:
        for p in a:
            print(ecrire(p))
        index_recent()
