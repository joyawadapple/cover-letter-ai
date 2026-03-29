.PHONY: help install-dev test test-backend test-frontend \
        test-unit test-integration test-e2e test-cov \
        test-frontend-watch lint

# ─── Install ──────────────────────────────────────────────────────────────────

install-dev:  ## Install all dev dependencies (backend + frontend)
	cd backend && pip install -r requirements-dev.txt
	cd frontend && npm install

# ─── Run all tests ────────────────────────────────────────────────────────────

test: test-backend test-frontend  ## Run entire test suite

# ─── Backend ─────────────────────────────────────────────────────────────────

test-backend:  ## Run all backend tests
	cd backend && python -m pytest

test-unit:  ## Run backend unit tests only (fast, no network)
	cd backend && python -m pytest tests/unit -v

test-integration:  ## Run backend integration tests (TestClient, fake Claude)
	cd backend && python -m pytest tests/integration -v

test-e2e:  ## Run backend end-to-end tests (full async pipeline)
	cd backend && python -m pytest tests/e2e -v

test-cov:  ## Run backend tests with HTML coverage report
	cd backend && python -m pytest \
	  --cov=. \
	  --cov-omit="tests/*,.venv/*" \
	  --cov-report=term-missing \
	  --cov-report=html:htmlcov
	@echo "Coverage report: backend/htmlcov/index.html"

# ─── Frontend ────────────────────────────────────────────────────────────────

test-frontend:  ## Run frontend tests (Vitest, single run)
	cd frontend && npm test

test-frontend-watch:  ## Run frontend tests in watch mode
	cd frontend && npm run test:watch

test-frontend-cov:  ## Run frontend tests with coverage
	cd frontend && npm run test:coverage

# ─── Help ────────────────────────────────────────────────────────────────────

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-25s\033[0m %s\n", $$1, $$2}'
