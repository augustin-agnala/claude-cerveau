# Ajoute au settings.json de Claude Code le dossier de mémoire et les hooks du Cerveau.
# Usage : jq --arg mem "$HOME/Cerveau/Memoire" --arg outils "$HOME/Cerveau/.outils" -f reglages.jq settings.json
# Chaque commande a un délai maximal : un montage figé ne doit jamais bloquer une session.
. + {
  autoMemoryDirectory: $mem,
  hooks: ((.hooks // {}) + {
    SessionStart: [{hooks: [{type: "command", timeout: 15,
      command: ("timeout 10 bash " + $outils + "/demarrage.sh 2>/dev/null || echo 'CERVEAU INACCESSIBLE : le coffre ne répond pas. Préviens l utilisateur ; n écris rien dedans.'")}]}],
    Stop:       [{hooks: [{type: "command", timeout: 30, command: ("timeout 25 python3 " + $outils + "/archiver.py --hook >/dev/null 2>&1; exit 0")}]}],
    PreCompact: [{hooks: [{type: "command", timeout: 30, command: ("timeout 25 python3 " + $outils + "/archiver.py --hook >/dev/null 2>&1; exit 0")}]}],
    SessionEnd: [{hooks: [{type: "command", timeout: 30, command: ("timeout 25 python3 " + $outils + "/archiver.py --hook >/dev/null 2>&1; exit 0")}]}]
  })
}
