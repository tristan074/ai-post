.PHONY: setup lint test db-migrate db-reset sync-sources seo-titles density-check cost-report dev-api dev-web

setup:
	uv sync
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from .env.example"; fi
	@if [ -f alembic.ini ]; then $(MAKE) db-migrate; else echo "Skip db-migrate (alembic.ini not found yet)"; fi

lint:
	uv run ruff check --fix src/ tests/
	uv run ruff format src/ tests/

test:
	uv run pytest tests/ -v

db-migrate:
	@mkdir -p data
	uv run alembic upgrade head

db-reset:
	rm -f data/ai-post.db
	uv run alembic upgrade head

sync-sources:
	uv run python -m src.sources

fetch-rss:
	uv run python -m src.sources.rss_fetcher

fetch-hn:
	uv run python -m src.sources.hn_fetcher

dedup:
	uv run python -m src.pipeline.dedup

cluster:
	uv run python -m src.pipeline.clustering

score:
	uv run python -m src.pipeline.scoring

summarize:
	uv run python -m src.pipeline.summarizer

classify:
	uv run python -m src.pipeline.classifier

browse:
	uv run python -m src.pipeline.browser

translate-wechat:
	uv run python -m src.platforms.wechat.preprocessor

extract-images:
	uv run python -m src.platforms.wechat.image_extractor

seo-titles:
	uv run python -m src.platforms.wechat.seo_title_generator

density-check:
	uv run python -m src.platforms.wechat.density_checker

cost-report:
	uv run python -m src.llm.cost_reporter

dev-api:
	uv run uvicorn src.api.main:app --reload --port 8000

dev-web:
	cd web && npm run dev
