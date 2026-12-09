#!/usr/bin/env bash
# Branche le Cerveau dans Claude Code sur une machine : sauvegarde settings.json, applique reglages.jq,
# installe le CLAUDE.md global. À lancer sur chaque machine (le coffre doit être accessible).
set -euo pipefail
C="${CERVEAU_DIR:-$HOME/Cerveau}"
O="$C/.outils"
S="$HOME/.claude/settings.json"

[ -f "$O/reglages.jq" ] || { echo "outils absents de $O" >&2; exit 1; }
mkdir -p "$HOME/.claude"
[ -f "$S" ] || echo '{}' > "$S"
cp -n "$S" "$S.avant-cerveau"
tmp=$(mktemp)
jq --arg mem "$C/Memoire" --arg outils "$O" -f "$O/reglages.jq" "$S" > "$tmp"
mv "$tmp" "$S"
if [ -f "$O/CLAUDE-global.md" ]; then
  cp -n "$HOME/.claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md.avant-cerveau" 2>/dev/null || true
  cp "$O/CLAUDE-global.md" "$HOME/.claude/CLAUDE.md"
fi
echo "Cerveau branché : $(jq -r .autoMemoryDirectory "$S")"
