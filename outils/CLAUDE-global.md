# Cerveau : mémoire unique de Claude (deux machines)

L'utilisateur veut que Claude **se souvienne de tout**, d'une session à l'autre et d'une machine à l'autre.
Sa mémoire est le coffre Obsidian `~/Cerveau`, le même sur ses deux machines :
- **machine-a** : le coffre y vit réellement ;
- **machine-b** : `~/Cerveau` y est un montage sshfs du coffre de machine-a, sans copie locale.

## Ce que contient le Cerveau
- `Memoire/` : la mémoire automatique de Claude Code (réglage `autoMemoryDirectory`). `MEMORY.md` est l'index chargé à chaque session, une note par sujet (machine, projet, décision, préférence, procédure).
- `Journal/AAAA-MM-JJ.md` : le journal des sessions.
- `Archives/<machine>/<AAAA-MM>/*.md` : chaque conversation passée, en entier, générée automatiquement (ne pas éditer).
- `.brut/` : la copie intégrale des transcriptions `.jsonl`.

## Avant de répondre
- Dès qu'une demande touche un projet, une machine ou un sujet déjà vu, **lis d'abord les notes concernées** dans `~/Cerveau/Memoire` (pars des hubs).
- Si un détail manque, **cherche dans les archives** avant de dire que tu ne sais pas : `grep -ril "mot" ~/Cerveau/Archives --include=*.md`. Les en-têtes contiennent `projet:`, `machine:`, `debut:` et `titre:`.
- Ne redemande jamais une information qui se trouve déjà dans le Cerveau.

## Pendant le travail : écrire au fil de l'eau
- Dès que tu apprends un fait durable (infrastructure, chemins, ports, décisions et leurs raisons, préférences, procédures qui marchent, pièges), **mets à jour la note du sujet tout de suite**.
- Une note par sujet, frontmatter `name` / `description` / `metadata.type`, liens `[[nom-de-note]]` entre notes. Mets à jour une note existante plutôt que d'en créer une en double. Préfixe le nom par son projet ou sa machine.
- N'édite pas `MEMORY.md` à la main : il est régénéré depuis les lignes `description` (`python3 ~/Cerveau/.outils/indexer.py`). Soigne donc la description : précise et datée.
- Dates absolues, jamais « hier ». Précise la machine concernée : « cette machine » est ambigu, la mémoire est partagée.
- **Jamais de secret** dans le Cerveau (mot de passe, jeton, clé). Note seulement où il est rangé.

## Journal (à chaque étape importante et en fin de travail)
Ajoute une entrée à la fin de `~/Cerveau/Journal/AAAA-MM-JJ.md` (crée le fichier s'il n'existe pas), toujours par ajout :

```
## HH:MM · <machine> · <projet> · <titre court>
- Fait : ...
- Décidé : ...
- Reste à faire : ...
- Notes mises à jour : [[...]]
```

## Si le Cerveau est inaccessible
Le hook de démarrage l'annonce (« CERVEAU INACCESSIBLE »). Dans ce cas : préviens l'utilisateur, n'écris rien dans `~/Cerveau`, et donne dans ta réponse finale la liste de ce qu'il faudra y noter.
