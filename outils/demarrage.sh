#!/usr/bin/env bash
# Hook SessionStart : dit à Claude où en est le Cerveau. Ce que le script écrit sur sa sortie est
# ajouté au contexte de la session (MEMORY.md, lui, est déjà chargé par Claude Code).
# Ne bloque jamais : le hook est lancé avec un délai maximal (voir reglages.jq).
C="${CERVEAU_DIR:-$HOME/Cerveau}"
machine="${CERVEAU_MACHINE:-$(hostname -s)}"

if [ ! -f "$C/Memoire/MEMORY.md" ]; then
  echo "CERVEAU INACCESSIBLE sur $machine : $C n'est pas monté (machine principale éteinte ou tunnel coupé)."
  echo "Préviens l'utilisateur dès ta première réponse. N'écris RIEN dans $C tant qu'il n'est pas revenu ;"
  echo "donne dans ta réponse finale la liste de ce qu'il faudra y noter."
  exit 0
fi

echo "Cerveau monté ($machine) : mémoire unique dans $C (Memoire/, Journal/, Archives/). Suis les consignes « Cerveau » du CLAUDE.md global."

j="$C/Journal/$(date +%F).md"
if [ -f "$j" ]; then
  echo; echo "## Journal d'aujourd'hui (fin)"; tail -n 40 "$j"
else
  dj=$(find "$C/Journal" -maxdepth 1 -name '*.md' 2>/dev/null | sort | tail -1)
  [ -n "$dj" ] && { echo; echo "## Dernier journal : $(basename "$dj" .md) (fin)"; tail -n 25 "$dj"; }
fi

# Notes écrites pendant une coupure du montage, mises de côté par avant-montage.sh.
if [ -n "$(ls -A "$C/00-Index/A-fusionner" 2>/dev/null)" ]; then
  echo; echo "Des notes écrites pendant une coupure attendent dans $C/00-Index/A-fusionner/ :"
  echo "fusionne-les dans Memoire/ et Journal/, puis supprime-les (et dis-le à l'utilisateur)."
fi

echo; sed -n '5,19p' "$C/00-Index/Sessions recentes.md" 2>/dev/null
exit 0
