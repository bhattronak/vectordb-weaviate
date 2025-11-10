.PHONY: help install install-dev run test lint format clean docker-up docker-down

help:
	@echo "Available commands:"
	@echo "  make install       - Install production dependencies"
	@echo "  make install-dev   - Install development dependencies"
	@echo "  make run           - Run the FastAPI application"
	@echo "  make test          - Run tests with pytest"
	@echo "  make lint          - Run all linters (pylint, flake8, mypy)"
	@echo "  make format        - Format code with black and isort"
	@echo "  make clean         - Clean up cache and temporary files"
	@echo "  make docker-up     - Start Weaviate with docker-compose"
	@echo "  make docker-down   - Stop Weaviate docker containers"

install:
	pip install --upgrade pip
	pip install -r requirements.txt

install-dev:
	pip install --upgrade pip
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

run:
	python main.py

run-reload:
	uvicorn main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest -v

test-coverage:
	pytest --cov=. --cov-report=html --cov-report=term

lint:
	@echo "Running pylint..."
	pylint main.py weaviate_client.py models.py image_embedder.py || true
	@echo "\nRunning flake8..."
	flake8 . || true
	@echo "\nRunning mypy..."
	mypy main.py || true

format:
	@echo "Formatting with black..."
	black .
	@echo "\nSorting imports with isort..."
	isort .

clean:
	@echo "Cleaning up..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.pyo" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	rm -rf build/ dist/ htmlcov/ .coverage
	@echo "Cleanup complete!"

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f

# Development workflow shortcuts
dev: install-dev
	@echo "Development environment ready!"

check: format lint test
	@echo "All checks complete!"

.DEFAULT_GOAL := help

