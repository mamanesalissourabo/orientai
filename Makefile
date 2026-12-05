# Commandes du projet (à lancer depuis la racine du dépôt).
BACKEND := backend
UV := uv --directory $(BACKEND)

.PHONY: install install-ml up down dev test lint format migrate revision ingest seed-catalog seed-opportunities jobs chat eval eval-smoke \n        front-install front-dev front-test front-lint front-build api-types

install:            ## Installe les dépendances backend (et dev)
	$(UV) sync

install-ml:         ## Ajoute le modèle d'embeddings local (sentence-transformers, torch)
	$(UV) sync --extra ml

up:                 ## Démarre PostgreSQL, Qdrant et Mailpit
	docker compose -f infra/docker-compose.yml up -d

down:
	docker compose -f infra/docker-compose.yml down

dev:                ## Lance l'API en rechargement automatique
	$(UV) run uvicorn orientai.main:app --reload --port 8000

test:
	$(UV) run pytest

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy src

format:
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

migrate:            ## Applique les migrations
	$(UV) run alembic upgrade head

revision:           ## Crée une migration : make revision m="message"
	$(UV) run alembic revision --autogenerate -m "$(m)"

ingest:             ## Reconstruit l'index Qdrant depuis knowledge_base/
	$(UV) run orientai ingest

chat:               ## Converse avec l'agent dans le terminal
	$(UV) run orientai chat

seed-catalog:       ## Importe le catalogue des établissements dans PostgreSQL
	$(UV) run orientai seed-catalog

seed-opportunities: ## Importe bourses et concours (après seed-catalog)
	$(UV) run orientai seed-opportunities

jobs:               ## Exécute une tâche planifiée : make jobs job=reminders|emails
	$(UV) run orientai jobs $(job)

eval:               ## Rejoue le jeu d'évaluation (vrai LLM) : make eval [only=id]
	$(UV) run orientai eval $(if $(only),--only $(only))

eval-smoke:         ## Sous-ensemble rapide du jeu d'évaluation (≈ 8 cas)
	$(UV) run orientai eval --smoke

# --- Frontend (Vite + React + TypeScript) ---------------------------------------
FRONT := npm --prefix frontend

front-install:      ## Installe les dépendances du frontend
	$(FRONT) ci

front-dev:          ## Lance le frontend (http://localhost:5173, /api relayé vers :8000)
	$(FRONT) run dev

front-test:
	$(FRONT) test

front-lint:         ## ESLint + vérification des types TypeScript
	$(FRONT) run lint
	$(FRONT) run typecheck

front-build:
	$(FRONT) run build

api-types:          ## Régénère les types TS du client API depuis l'OpenAPI du backend
	$(UV) run orientai openapi --output openapi.json
	$(FRONT) run api-types
