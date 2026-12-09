#!/usr/bin/env bash
# ExecStartPost du montage : reverse les fichiers mis de côté dans 00-Index/A-fusionner/.
# Claude les fusionnera dans les notes (le hook de démarrage le lui signale).
C="${CERVEAU_DIR:-$HOME/Cerveau}"
machine="${CERVEAU_MACHINE:-$(hostname -s)}"
for _ in 1 2 3 4 5 6 7 8 9 10; do mountpoint -q "$C" && break; sleep 1; done
mountpoint -q "$C" || exit 0
for d in "$HOME"/.cache/cerveau/en-attente/*/; do
  [ -d "$d" ] || continue
  dest="$C/00-Index/A-fusionner/${machine}-$(basename "$d")"
  mkdir -p "$dest"
  cp -a "$d"/. "$dest"/ && rm -rf "$d"
done
exit 0
