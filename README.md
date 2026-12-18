# ETIP – Espirit Tender Intelligence Platform

Internal AI-assisted tender analysis, capability matching, compliance, and proposal preparation platform for **Espirit Technologies Pvt. Ltd.**

> **Phase Status:** All Phase 1 specifications ([`docs/`](./docs/README.md)) and all 18 core modules across Waves 1–5 (Phases 2–6) are implemented.

---

## Architecture Overview
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router
- **Backend:** Python 3.11, FastAPI (Modular Monolith / Hexagonal Ports & Adapters), SQLAlchemy 2 (Async), Alembic
- **Data & AI:** PostgreSQL 16, Qdrant, Redis 7, Celery, MinIO (S3), Pluggable LLM/Embedding Providers (OpenAI, Anthropic, Gemini, Ollama)

---

## Quick Start (Docker Compose)

1. **Create environment file:**
   ```bash
   cp .env.example .env
   ```
   Update `JWT_SECRET_KEY`, `APP_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, and `S3_SECRET_KEY` in `.env`.
   Generate a valid Fernet key:
   ```bash
   python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

2. **Start core stack (or include `--profile local-ai` for Ollama):**
   ```bash
   docker compose up -d --build
   ```

3. **Seed initial roles & bootstrap Admin user:**
   ```bash
   docker compose exec api python -m app.scripts.seed
   ```

4. **Access ETIP:**
   - Web UI: `http://localhost:3000`
   - API Docs (Swagger): `http://localhost:8000/api/v1/docs`
   - MinIO Console: `http://localhost:9001`

---

## Local Development (Without Docker)

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
python -m app.scripts.seed
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Running Tests
```bash
cd backend
pytest tests/unit -v
# Or pure-stdlib unit suite (works offline without FastAPI installed):
python3 -m unittest discover -s tests/unit -p "test_*.py" -v
```
