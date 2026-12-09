---
name: demo-api-deploiement
description: "demo-api (exemple) : déploiement Docker Compose sur machine-b, port interne 8080, procédure vérifiée le 15/01/2026 et piège de la migration"
metadata:
  type: reference
---

## Procédure (vérifiée le 15/01/2026 sur machine-b)
1. `cd ~/demo-api && git pull`
2. `docker compose build api`
3. Sauvegarde de la base avant migration : `docker compose exec -T db pg_dump -Fc demo > ~/sauvegardes/avant-$(date +%F).dump`
4. `docker compose up -d api` puis `curl -fsS http://127.0.0.1:8080/sante`

## Piège rencontré
Le 14/01/2026, la migration est partie avant la sauvegarde (étapes inversées) : aucune perte, mais l'ordre ci-dessus est désormais la règle.

## Secrets
Mot de passe de la base : dans `~/demo-api/.env` (mode 600) sur machine-b. Jamais recopié ici.

Liens : [[demo-api]]
