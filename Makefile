.DEFAULT_GOAL := help

.PHONY: help install dev-fe dev-be lint format \
        format-check typecheck test build check

help:
	@echo "Football Ops - Development Commands"
	@echo ""
	@echo "make install       Install dependencies"
	@echo "make dev           Run the working tree at localhost:3000 using the configured Supabase project"
	@echo "make dev-fe        Start frontend"
	@echo "make dev-be        Start backend"
	@echo "make lint          Run linters"
	@echo "make format        Format code"
	@echo "make format-check  Check formatting"
	@echo "make typecheck     Run type checkers"
	@echo "make test          Run backend tests"
	@echo "make build         Build frontend"
	@echo "make check         Run quality checks"

install:
	cd frontend && pnpm install --frozen-lockfile
	cd backend && uv sync --locked

.PHONY: dev
dev:
	bash scripts/dev.sh

dev-fe:
	cd frontend && pnpm dev

dev-be:
	cd backend && uv run uvicorn app.main:app --env-file .env --reload --port 8000

lint:
	cd frontend && pnpm lint
	cd backend && uv run ruff check .

format:
	cd frontend && pnpm format
	cd backend && uv run ruff check --fix .
	cd backend && uv run ruff format .

format-check:
	cd frontend && pnpm format:check
	cd backend && uv run ruff format --check .

typecheck:
	cd frontend && pnpm typecheck
	cd backend && uv run pyright

test:
	cd backend && uv run pytest

build:
	cd frontend && pnpm build

check: lint format-check typecheck test build
.PHONY: test-postgres
test-postgres:
	./scripts/test-postgres.sh

.PHONY: test-m5-browser
test-m5-browser:
	./scripts/test-m5-browser.sh
