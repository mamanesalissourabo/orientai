# Commandes du projet (à lancer depuis la racine du dépôt).
BACKEND := backend
UV := uv --directory $(BACKEND)

.PHONY: install up down dev test lint format typecheck migrate revision

install:            ## Installe les dépendances backend (et dev)
	$(UV) sync

up:                 ## Démarre PostgreSQL et Qdrant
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
