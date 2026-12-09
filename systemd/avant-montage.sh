#!/usr/bin/env bash
# ExecStartPre du montage : si des fichiers ont été écrits dans le point de montage pendant que le
# coffre était absent, on les met de côté pour les reverser une fois le montage revenu.
C="${CERVEAU_DIR:-$HOME/Cerveau}"
fusermount3 -uz "$C" 2>/dev/null
if ! mountpoint -q "$C" && [ -n "$(ls -A "$C" 2>/dev/null)" ]; then
  d="$HOME/.cache/cerveau/en-attente/$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$d"
  mv "$C"/* "$C"/.[!.]* "$d"/ 2>/dev/null
fi
exit 0
