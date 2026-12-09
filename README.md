# claude-cerveau

Mémoire persistante pour Claude Code, partagée entre deux machines : un coffre Obsidian unique, des notes tenues par Claude, l'archive complète de chaque conversation et des hooks qui relient le tout.

![Python](https://img.shields.io/badge/Python-3-3776AB)
![Bash](https://img.shields.io/badge/Bash-4EAA25)
![systemd](https://img.shields.io/badge/systemd-units-334155)
![Obsidian](https://img.shields.io/badge/Obsidian-vault-7C3AED)

![Architecture](docs/diagrams/architecture.svg)

> **English summary.** "Cerveau" gives Claude Code a long-term memory shared by two machines: a single Obsidian vault on the workstation, mounted by the lab server over sshfs through a reverse SSH tunnel, so there is never a second copy to reconcile. Claude Code's auto-memory points into the vault, a regenerated index keeps the always-loaded file short, and hooks archive every conversation as Markdown plus a raw copy. The repository contains the tools (archiver, indexer, hooks, systemd units), a fictional example vault and the post-mortem of an sshfs mount that caused kernel panics on the server.

## Vue d'ensemble

Outil personnel en service depuis fin novembre 2026, sur un poste de travail (machine A) et un serveur de lab (machine B). Point de départ : une mémoire automatique de Claude Code éclatée en **58 dossiers** (un par dossier de travail, voire par session SSH), différente d'une machine à l'autre. Objectif : une mémoire unique, conservée d'une session et d'une machine à l'autre, sans gestion manuelle.

## Points clés

- **Un seul coffre, jamais deux copies** : le coffre vit sur la machine A (qui a la place) ; la machine B (disque presque plein) le monte par sshfs. Pas de synchronisation bidirectionnelle, donc pas de conflit.
- **Mémoire de Claude Code dans le coffre** : `autoMemoryDirectory` des deux machines pointe vers `~/Cerveau/Memoire` ; notes lisibles dans Obsidian, avec le graphe des liens `[[note]]`.
- **Mémoire tenue par Claude** : un `CLAUDE.md` global impose de lire les notes du sujet avant de répondre, de chercher dans les archives avant de dire « je ne sais pas », d'écrire tout de suite un fait durable, de tenir un journal, de ne jamais y mettre de secret.
- **Archivage intégral** : chaque conversation archivée en Markdown lisible et en copie brute, au fil de l'eau par des hooks, avec un rattrapage périodique.
- **Hooks non bloquants** : délai maximal, exécution détachée, sortie toujours à 0.

## Architecture

### Coffre

```
~/Cerveau/
├── Memoire/            mémoire automatique de Claude Code
│   ├── MEMORY.md       index chargé à chaque session (régénéré, jamais édité à la main)
│   ├── <hub>.md        un hub par machine ou projet, qui liste toutes ses notes
│   └── <hub>-<sujet>.md, feedback-<consigne>.md ...
├── Journal/AAAA-MM-JJ.md       une page par jour, entrées ajoutées par chaque session
├── Archives/<machine>/<AAAA-MM>/*.md    chaque conversation complète, en Markdown
├── .brut/              copie intégrale des transcriptions .jsonl (cachée dans Obsidian)
├── 00-Index/           sessions récentes (généré), notes à fusionner après une coupure
└── .outils/            les outils de ce dépôt
```

- **Une note par sujet**, frontmatter `name`, `description`, `metadata.type` ; nom préfixé par son hub (`projet-sujet`).
- **`MEMORY.md` court**, chargé en entier à chaque session : l'indexeur le reconstruit à partir des lignes `description` (une ligne par hub, une par consigne) et réécrit dans chaque hub la liste complète de ses notes, entre deux marqueurs, sans toucher au texte écrit à la main.
- **Consignes de l'utilisateur** (`feedback-*`) dans une section dédiée de l'index, lue à chaque session.
- **Archives cherchables** : en-tête `machine`, `projet`, `debut`, `fin`, `titre` ; un `grep -ril` sur `Archives/` retrouve une procédure passée en quelques secondes.

### Cycle d'une session

![Cycle d'une session](docs/diagrams/cycle-session.svg)

| Moment | Mécanisme |
|---|---|
| Démarrage | hook `SessionStart` : `demarrage.sh` vérifie que le coffre est là, injecte la fin du journal du jour et les sessions récentes, signale les notes à fusionner |
| Pendant | consignes du `CLAUDE.md` global : lire, chercher, écrire au fil de l'eau, journal |
| À chaque fin de tour | hook `Stop` : `archiver.py --hook` réarchive la session, au plus une fois toutes les 90 s, détaché en arrière-plan avec un verrou par session |
| Compaction, fin de session | hooks `PreCompact` et `SessionEnd` : archivage immédiat |
| Toutes les 30 min | timer sur la machine A : rapatrie les transcriptions de B par rsync, régénère l'index, archive ce qui a changé (scan incrémental sur taille et date) |

Chaque hook a un `timeout` et finit par `exit 0` : un coffre inaccessible ne bloque jamais une session.

### Accès depuis la machine B

- **Tunnel inverse** : la machine A maintient `ssh -R 127.0.0.1:22722:127.0.0.1:22` vers B (service systemd utilisateur, relance automatique). B joint A quel que soit le réseau de A (maison, VPN, partage de connexion), sans port ouvert sur A.
- **Montage** : service systemd utilisateur sur B, sshfs à travers le tunnel.
- **Coupure** : machine A éteinte, le hook de démarrage affiche « CERVEAU INACCESSIBLE » ; Claude prévient, n'écrit rien dans le coffre et liste ce qu'il faudra y noter. Ce qui a été écrit dans le point de montage vide est mis de côté avant remontage, puis reversé dans `00-Index/A-fusionner/` et fusionné à la session suivante.

## Stack

| Domaine | Outils |
|---|---|
| Outils | Python 3 (archiveur, indexeur), Bash, `jq` |
| Accès distant | OpenSSH (tunnel inverse), sshfs, FUSE 3, rsync |
| Orchestration | unités et timers systemd utilisateur, hooks Claude Code |
| Consultation | Obsidian |

## Démarrage rapide

Prérequis : Claude Code sur les deux machines, Python 3, `jq`, `rsync`, `sshfs` et `fuse3` sur B, une clé SSH de B vers A et de A vers B.

```bash
# Machine A : le coffre et les outils
mkdir -p ~/Cerveau/{Memoire,Journal,Archives,00-Index}
cp -r outils ~/Cerveau/.outils
cp exemple-coffre/Memoire/*.md ~/Cerveau/Memoire/          # pour partir d'un exemple
~/Cerveau/.outils/installer-hooks.sh                       # settings.json + CLAUDE.md global
cp systemd/cerveau-tunnel.service systemd/cerveau-synchro.* ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now cerveau-tunnel.service cerveau-synchro.timer

# Machine B : le montage
mkdir -p ~/Cerveau ~/.local/bin
install -m 755 systemd/avant-montage.sh ~/.local/bin/cerveau-avant-montage
install -m 755 systemd/apres-montage.sh ~/.local/bin/cerveau-apres-montage
cat systemd/ssh_config.exemple >> ~/.ssh/config            # hôte « cerveau » via le tunnel (à adapter)
cp systemd/cerveau-montage.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now cerveau-montage.service
mountpoint ~/Cerveau && ~/Cerveau/.outils/installer-hooks.sh
```

Variables : `CERVEAU_DIR` (racine du coffre), `CERVEAU_MACHINES` (préfixe de dossier vers nom de machine, pour ranger les archives), `CERVEAU_ALIAS` (regrouper plusieurs dossiers sous un même projet), `CERVEAU_DISTANT` (hôte SSH de la seconde machine pour le rattrapage).

Essai sans installation, sur le coffre d'exemple :

```bash
CERVEAU_DIR=exemple-coffre python3 outils/indexer.py
CERVEAU_DIR=/tmp/coffre-essai CERVEAU_CACHE=/tmp/coffre-essai/.cache python3 outils/archiver.py --scan ~/.claude/projects
```

## Structure du dépôt

```
.
├── outils/
│   ├── archiver.py          transcriptions .jsonl vers Markdown + copie brute, hook et scan
│   ├── indexer.py           MEMORY.md et listes des hubs, depuis les descriptions
│   ├── demarrage.sh         hook SessionStart
│   ├── synchro.sh           rattrapage périodique (rsync, index, scan)
│   ├── reglages.jq          réglages et hooks ajoutés au settings.json de Claude Code
│   ├── installer-hooks.sh   applique reglages.jq et le CLAUDE.md global
│   └── CLAUDE-global.md     consignes données à Claude
├── systemd/                 tunnel (A), rattrapage (A), montage et scripts associés (B), réglage noyau
├── exemple-coffre/          coffre fictif : trois notes, l'index généré, un journal, une archive générée
└── docs/diagrams/           sources Graphviz (.dot) et SVG
```

Coffre d'exemple **entièrement fictif** (projet `demo-api`, machines `machine-a` et `machine-b`) ; son `MEMORY.md`, la liste du hub et l'archive sont produits par les outils de ce dépôt à partir d'une transcription fictive.

## Incidents

| Date | Symptôme | Cause | Correction |
|---|---|---|---|
| 27/11/2026 | au premier archivage, 91 notes sur 466 seulement | collisions de noms de fichiers entre sous-agents, invites de commandes prises pour des titres | identifiant de session dans le nom du fichier, ancienne note remplacée au réarchivage |
| 30/11/2026 | le serveur redémarre trois fois | panique `hung_task` : un `ls` bloqué plus de 180 s dans FUSE pendant que A s'était déconnectée ; `kernel.hung_task_panic=1` (réglage d'auto-réparation du serveur) transforme ce blocage en panique ; l'option `reconnect` de sshfs fait attendre les requêtes indéfiniment | `reconnect` retiré, détection de coupure par `ServerAliveInterval` |
| 01/12/2026 | nouvelle panique | même mécanisme, cette fois dans `fuse_readdir` : retirer `reconnect` ne suffit pas | montage arrêté la nuit, écritures mises de côté |
| 08/12/2026 | panique, puis démarrage figé plusieurs heures | même cause au départ de A ; un défaut de pilote au redémarrage a bloqué le démarrage jusqu'à une intervention manuelle | voir ci-dessous |
| 09/12/2026 | | | `kernel.hung_task_panic=0` : une tâche bloquée redevient un simple avertissement dans le journal du noyau ([systemd/90-hung-task.conf](systemd/90-hung-task.conf)) |

Cause racine : un montage réseau susceptible de se figer sur un serveur réglé pour paniquer à la première tâche bloquée (réglage d'auto-réparation pensé pour les gels du disque). Chaque option a été vérifiée dans la trace de crash (kdump) avant d'être changée.

## Exploitation

Relevés sur le coffre réel :

| Mesure | Valeur |
|---|---|
| Dossiers de mémoire avant le Cerveau (27/11/2026) | 58, sur deux machines |
| Historique récupéré à la mise en place | 76 conversations et 391 sessions de sous-agents, 467 notes, 110 Mo ; copie brute 2,3 Go |
| Notes de mémoire au 09/12/2026 | 254, rattachées à des hubs |
| Conversations archivées au 09/12/2026 | 670 notes, 169 Mo |

## État du projet

- En service sur les deux machines.
- Différences avec l'installation réelle : chemins, noms de machines et d'utilisateurs remplacés par des variables ou par `machine-a`, `machine-b`, `ops` ; l'indexeur réel classe les notes par une table de préfixes écrite en dur, celui-ci par un champ `hub: true` dans le frontmatter ; l'archiveur de ce dépôt produit du Markdown sans emoji et son cache est configurable.
- `cerveau-tunnel.service` et `cerveau-synchro.*` **reconstruits** à partir de la documentation du projet (poste de travail inaccessible pendant la préparation du dépôt) ; unité de montage et scripts associés repris de la machine B.
- Machine A éteinte : pas de mémoire sur la machine B (pas de copie, pas de conflit).
- La clé SSH de montage donne à B un accès complet à A ; une clé restreinte à `internal-sftp` sur un compte dédié serait plus propre.
- Qualité de la mémoire dépendante de la discipline d'écriture de Claude ; consignes du `CLAUDE.md`, journal et archives complètes compensent les oublis.

## Mon rôle

- Projet personnel, mené seul : organisation du coffre et règles d'écriture ; fusion des 58 dossiers de mémoire et de 39 anciennes notes du serveur en notes par sujet reliées par des hubs.
- Outils : archiveur, indexeur, hook de démarrage, rattrapage périodique, installation des hooks.
- Accès depuis la seconde machine (tunnel inverse, montage sshfs, protection contre l'écriture pendant une coupure) et diagnostic des paniques noyau.
- Reprise de l'historique (467 archives) et distillation en notes de connaissance par une équipe de sous-agents (extraction par lots, regroupement par sujet, fusion dans les notes existantes).

## Licence

MIT, voir [LICENSE](LICENSE).
