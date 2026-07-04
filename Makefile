.PHONY: up down logs test verify lint demo report

up:
	docker compose up --build

down:
	docker compose down --remove-orphans

logs:
	docker compose logs -f --tail=200

test:
	cd backend && python -m pytest -q

verify:
	./scripts/verify.sh

lint:
	cd backend && python -m compileall -q app

demo:
	curl -sS -X POST http://localhost:8000/api/v1/projects/demo | python -m json.tool

report:
	@echo "Run make demo, copy analysis id, then open /api/v1/analyses/<id>/report.md"
