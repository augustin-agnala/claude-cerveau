#!/usr/bin/env bash
# Rattrapage périodique (timer systemd sur la machine qui porte le coffre) : rapatrie les
# transcriptions de la seconde machine, régénère l'index, puis archive tout ce qui a changé
# (Markdown + copie brute intégrale). Filet de sécurité si un hook a raté.
# Variables : CERVEAU_DISTANT (hôte SSH de la seconde machine, ex. "machine-b"), CERVEAU_DIR.
set -u
C="${CERVEAU_DIR:-$HOME/Cerveau}"
O="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CACHE="$HOME/.cache/cerveau/distant"
mkdir -p "$CACHE"

if [ -n "${CERVEAU_DISTANT:-}" ]; then
  rsync -a --timeout=60 -e "ssh -o BatchMode=yes -o ConnectTimeout=10 -o LogLevel=ERROR" \
    "${CERVEAU_DISTANT}:.claude/projects/" "$CACHE/" \
    || echo "machine distante injoignable : archivage local seulement"
fi

CERVEAU_DIR="$C" python3 "$O/indexer.py" >/dev/null
exec env CERVEAU_DIR="$C" python3 "$O/archiver.py" --scan "$HOME/.claude/projects" "$CACHE"
