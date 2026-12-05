# OrientAI

Assistant IA d'orientation post-bac pour les bacheliers nigériens et leurs parents.
Version de production succédant au POC `mentorai`.

## Structure

```
backend/         API FastAPI (async), agent IA, RAG, guardrails — package src/orientai
  src/orientai/  core/ (config, logging, erreurs) · db/ · api/ · domain/ · ai/ · rag/ · guardrails/
  alembic/       migrations PostgreSQL
  tests/         unit/ (hermétiques) · integration/ · eval/ (LLM, opt-in)
frontend/        React + TypeScript + Vite, design system Metronic
knowledge_base/  fiches sourcées + metadata.yaml
infra/           docker-compose (PostgreSQL, Qdrant, Mailpit, Ollama)
```

## Démarrage (développement)

Prérequis : [uv](https://docs.astral.sh/uv/), Node.js 24, Docker, Ollama (GPU local).

```bash
cp .env.example .env
make install        # dépendances backend (Python 3.12 installé automatiquement par uv)
make install-ml     # sentence-transformers (embeddings bge-m3)
make up             # PostgreSQL (port hôte 55432) + Qdrant (6333) + Mailpit (8025)
make migrate
make seed-catalog   # établissements et formations (knowledge_base/datasets/catalog)
make seed-opportunities  # bourses et concours (après seed-catalog)
make ingest         # indexe knowledge_base/ dans Qdrant
make dev            # API sur http://localhost:8000 — docs : /docs

make front-install
make front-dev      # interface sur http://localhost:5173
```

Le serveur Vite relaie `/api` vers l'API (port 8000) : navigateur et API partagent la
même origine, ce qui permet au cookie de rafraîchissement (httpOnly, SameSite=Strict)
de fonctionner sans CORS. Après une modification des routes ou des schémas du backend,
`make api-types` régénère le client TypeScript typé (`frontend/src/shared/api/schema.d.ts`).

Le PostgreSQL de Docker est publié sur le port **55432** pour ne pas entrer en conflit
avec un PostgreSQL installé sur la machine (modifiable via `POSTGRES_PORT`).
Sans Docker, Qdrant peut tourner en mode embarqué : `QDRANT_PATH=data/qdrant`.

## Notifications, e-mails et tâches planifiées

L'API démarre un planificateur (APScheduler) : rappels d'échéance chaque jour à
`REMINDERS_HOUR` (heure de Niamey) et envoi groupé des notifications par e-mail toutes les
`EMAIL_DIGEST_MINUTES`. En dev, Mailpit capture les e-mails : http://localhost:8025
(`SMTP_HOST=localhost`, `SMTP_PORT=1025`). Sans `SMTP_HOST`, les e-mails sont seulement
journalisés. En production, n'activer `SCHEDULER_ENABLED` que sur un seul processus.

```bash
make jobs job=reminders   # crée tout de suite les rappels d'échéance
make jobs job=emails      # envoie tout de suite les notifications en attente
```

## Back-office

Les YAML de `knowledge_base/` restent la référence : le back-office (`/admin`, réservé aux
administrateurs) signale les fiches à revérifier (fichier et entrée à mettre à jour), détecte
les YAML modifiés depuis le dernier import, relance les imports et l'indexation, et garde
l'historique des opérations. L'indexation tourne en arrière-plan dans l'API ; l'assistant
continue d'utiliser l'ancien index jusqu'à la bascule finale.

```bash
cd backend && uv run orientai create-admin admin@exemple.org   # mot de passe demandé
```

Les imports lancés en ligne de commande (`make seed-catalog`, `make seed-opportunities`)
sont eux aussi journalisés.

## Agent IA en ligne de commande

```bash
ollama pull qwen3:4b-instruct
make chat           # conversation dans le terminal
make eval           # jeu d'évaluation (tests/eval/cases.yaml) ; make eval only=amci
```

## Qualité

```bash
make test           # pytest
make lint           # ruff + mypy (strict)
make front-test     # vitest
make front-lint     # eslint + tsc
```

## Principes

- **Le LLM propose, le code valide** : intentions classées en JSON contraint, réponses vérifiées (sources citées, aucun chiffre inventé).
- **Comportement décrit en données** : prompts versionnés et entonnoir d'orientation en YAML, pas en dur dans le code.
- **Couches** : router → service → repository ; les services lèvent des erreurs métier, traduites en HTTP dans `core/errors.py`.
- **Injection de dépendances** via `api/dependencies.py`, remplaçables dans les tests.
