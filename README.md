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
infra/           docker-compose (PostgreSQL, Qdrant, Ollama)
```

## Démarrage (développement)

Prérequis : [uv](https://docs.astral.sh/uv/), Docker, Ollama (GPU local).

```bash
cp .env.example .env
make install        # dépendances backend (Python 3.12 installé automatiquement par uv)
make up             # PostgreSQL + Qdrant
make migrate
make dev            # API sur http://localhost:8000 — docs : /docs
```

## Qualité

```bash
make test           # pytest
make lint           # ruff + mypy (strict)
```

## Principes

- **Le LLM propose, le code valide** : intentions classées en JSON contraint, réponses vérifiées (sources citées, aucun chiffre inventé).
- **Comportement décrit en données** : prompts versionnés et entonnoir d'orientation en YAML, pas en dur dans le code.
- **Couches** : router → service → repository ; les services lèvent des erreurs métier, traduites en HTTP dans `core/errors.py`.
- **Injection de dépendances** via `api/dependencies.py`, remplaçables dans les tests.
