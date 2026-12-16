# ==============================================================================
# JamSejuk Monorepo - Pintasan Perintah Pengembang (Makefile)
# Untuk pengguna Windows PowerShell tanpa GNU Make, lihat panduan di README.md
# atau docs/guides/RUNBOOK.md.
# ==============================================================================

.PHONY: help ingest pull-feedback transform sync backend frontend test

help:
	@echo "Target JamSejuk:"
	@echo "  make ingest        - Tarik data cuaca & kualitas udara ke Parquet Bronze"
	@echo "  make pull-feedback - Tarik incremental app_user_feedback ke Parquet Bronze"
	@echo "  make transform     - Jalankan dbt build & dbt test di DuckDB"
	@echo "  make sync          - Sinkronkan 3 tabel Gold ke PostgreSQL/SQLite & hangatkan cache API"
	@echo "  make backend       - Jalankan server FastAPI lokal (port 8000)"
	@echo "  make frontend      - Jalankan server Next.js lokal (port 3000)"
	@echo "  make test          - Jalankan seluruh rangkaian pengujian otomatis (backend, pipeline, dbt, frontend)"

ingest:
	cd pipeline && uv run python -m ingestion.run_ingestion

pull-feedback:
	cd pipeline && uv run python -m ingestion.feedback_puller

transform:
	cd pipeline/dbt && uv run dbt build --profiles-dir .

sync:
	cd pipeline && uv run python sync_to_postgres.py

backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && uv run pytest -q
	cd pipeline && uv run pytest -q
	cd pipeline/dbt && uv run dbt test --profiles-dir .
	cd frontend && npm test -- --run
