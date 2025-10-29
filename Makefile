.PHONY: install dev run test lint typecheck format clean docker-build docker-run

install:
	poetry install --no-interaction --no-ansi

dev:
	poetry install --no-interaction --no-ansi
	poetry run pre-commit install

run:
	poetry run python -m src.main

test:
	poetry run pytest tests/ -v

lint:
	poetry run ruff check src/ tests/

typecheck:
	poetry run mypy src/ tests/

format:
	poetry run black src/ tests/
	poetry run ruff check --fix src/ tests/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true

docker-build:
	docker build -t arbitrage-mcp:latest .

docker-run:
	docker run --rm -it arbitrage-mcp:latest
