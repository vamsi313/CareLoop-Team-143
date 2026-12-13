.PHONY: dev seed reset-demo test lint

dev:
	@echo "Starting CareLoop backend and frontend..."
	@powershell -ExecutionPolicy Bypass -File scripts/dev.ps1

seed:
	cd backend && .venv\Scripts\python.exe -m app.services.seed_cli seed

reset-demo:
	cd backend && .venv\Scripts\python.exe -m app.services.seed_cli reset

test:
	cd backend && .venv\Scripts\pytest.exe
	cd frontend && npm test

lint:
	cd backend && .venv\Scripts\ruff.exe check app tests
	cd frontend && npm run lint
