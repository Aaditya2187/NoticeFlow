.PHONY: up down migrate bot api worker test start start-dev

up:
	docker compose up -d postgres redis

down:
	docker compose down

start:
	docker compose up -d postgres redis && docker compose run --rm migrate && docker compose up -d api bot worker

start-dev:
	powershell -ExecutionPolicy Bypass -File scripts/start-dev.ps1

migrate:
	alembic upgrade head

bot:
	python -m secondbrain.bot.main

api:
	uvicorn secondbrain.main:app --reload --app-dir src

worker:
	arq secondbrain.worker.main.WorkerSettings

test:
	pytest
