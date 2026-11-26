.PHONY: install db migrate api web test lint format build directory
install:
	npm ci
	cd apps/api && uv sync --locked --python 3.12
db:
	docker compose up -d db
migrate:
	cd apps/api && uv run alembic upgrade head
api:
	cd apps/api && uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
web:
	npm run dev
test:
	cd apps/api && uv run pytest
	npm test
lint:
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	npm run lint
	npm run typecheck
format:
	cd apps/api && uv run ruff format . && uv run ruff check . --fix
	npm run format -w apps/web
build:
	npm run build
directory:
	cd apps/api && uv run python -m app.cli

.PHONY: worker evaluate
worker:
	cd apps/api && uv run python -m app.workers.research
evaluate:
	cd apps/api && uv run python -m app.ai.evaluation
