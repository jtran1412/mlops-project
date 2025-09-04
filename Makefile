.PHONY: help install test lint format clean docker-build docker-run

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

test: ## Run tests
	pytest tests/ -v --cov=src

lint: ## Run linting
	flake8 src/ tests/
	mypy src/

format: ## Format code
	black src/ tests/
	isort src/ tests/

clean: ## Clean cache files
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +

docker-build: ## Build Docker image
	docker build -f deployment/docker/Dockerfile.api -t mlops-stock-api .

docker-run: ## Run Docker container
	docker-compose -f deployment/docker/docker-compose.yml up

monitoring: ## Start monitoring stack
	python scripts/monitoring/start_monitoring.py

api: ## Start API server
	uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

experiments: ## Run ML experiments
	python scripts/training/run_experiments.py --run-all
