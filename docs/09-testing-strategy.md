# 09 – Testing & QA Strategy
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Quality Objectives
Because ETIP governs binding tender compliance and commercial bids, testing must guarantee:
1. **Zero arithmetic or rounding defects** in deterministic commercial pricing.
2. **Zero unauthorized data exposure** across the 6 RBAC roles.
3. **Zero ungrounded capability claims** bypassing the anti-hallucination validator.
4. **Reliable document extraction** across native PDFs, scanned PDFs, DOCX, and XLSX.

---

## 2. Testing Pyramid & Coverage Targets

| Layer | Tools | Scope & Targets |
| :--- | :--- | :--- |
| **Unit Tests** | `pytest`, `pytest-asyncio`, `vitest`, Testing Library | >= 80% backend coverage; **100% branch coverage** on Commercial Engine, Bid/No-Bid Hard Gates, Workflow State Machine, Grounding Validator, and RBAC guards |
| **Integration Tests** | `pytest` + Docker/Testcontainers (PostgreSQL, Qdrant, Redis, MinIO) | Alembic migrations, SQLAlchemy queries, Qdrant filtered retrieval, Celery task execution, FastAPI endpoints with real DB transactions |
| **AI Golden Eval Suite** | Custom `pytest` eval runner + fixture RFPs | Measure requirement extraction recall, page-number citation accuracy, and zero-hallucination behavior on missing-evidence traps |
| **End-to-End (E2E)** | Playwright (TypeScript) | Critical user journeys from Login -> Upload -> Verify -> Bid Gate -> Pricing -> Approval -> ZIP Export |
| **Static & Security QA** | `ruff`, `mypy`, `eslint`, `tsc`, `bandit`, `pip-audit`, `trivy` | Zero high/critical CVEs, strict type checking, zero lint errors on every PR |

---

## 3. Critical Test Scenarios by Domain

### 3.1 Deterministic Commercial Engine (Module 12)
- Verify `Decimal` precision and `ROUND_HALF_UP` across T&M, Fixed Price, Milestone, and BoQ schedules.
- Verify multi-currency FX conversion, overhead/contingency compounding order, discount application, and GST/tax calculation.
- Verify `below_margin_threshold` flag triggers accurately at boundary (e.g., 19.99% vs 20.00%).
- Verify zero LLM calls occur anywhere inside the `commercial` package.

### 3.2 RBAC & Commercial Isolation (Modules 12 & 16)
- Matrix test every endpoint against all 6 roles (`200/201` vs `403 Forbidden`).
- Verify `DeliveryPM` cannot query `rate_cards`, `commercial_snapshots`, or receive unit rates in `wbs` responses.
- Verify `TenderManager` receives summary totals only and never `hourly_cost_rate` or `gross_margin_pct`.
- Verify `TechReviewer` receives `403` on all commercial and audit endpoints.

### 3.3 Anti-Hallucination & Policy Guardrails (Modules 5, 8, 11, 17)
- Inject a mock LLM response citing a non-existent `knowledge_chunk_id` -> verify Grounding Validator rejects/downgrades to `MISSING_EVIDENCE`.
- Inject a mock LLM response claiming `FULL` match with empty `cited_chunk_ids` -> verify server blocks save as `FULL`.
- Set tender `ai_policy = LOCAL_ONLY` -> verify `LLMGateway` raises `PolicyViolationError` if only cloud providers are active, and routes strictly to Ollama when configured.

### 3.4 Document Processing & Provenance (Modules 3 & 4)
- Parse fixture native PDF (multi-column + tables), scanned image-only PDF (OCR path), `.docx`, `.xlsx`, and `.zip` bundle.
- Assert every extracted block preserves accurate `page_number` and non-empty `content_text`.
- Assert Zip-Slip (`../../etc/passwd`) and invalid magic-byte (`.exe` renamed to `.pdf`) uploads are rejected with `400/422`.

### 3.5 Golden Dataset AI Evaluation (Pre-Release & Model Upgrades)
Maintain a versioned `tests/golden_rfps/` suite (3–5 sanitized representative RFPs + mock Knowledge Repo):
- **Metric 1:** Mandatory eligibility requirement recall >= 95%.
- **Metric 2:** Page citation accuracy >= 98%.
- **Metric 3:** Deliberately absent capabilities (e.g., missing certification) flagged as `MISSING_EVIDENCE` 100% of the time.

---

## 4. CI/CD PR Gate Pipeline (GitHub Actions)
Every Pull Request targeting `main` must pass:
1. `backend-lint-type`: `ruff check`, `ruff format --check`, `mypy app`.
2. `backend-tests`: `pytest tests/unit tests/integration` + Alembic drift check (`alembic check`).
3. `frontend-checks`: `eslint`, `tsc --noEmit`, `vitest run`, `vite build`.
4. `security-scans`: `bandit -r app`, `pip-audit`, `npm audit --audit-level=high`, `gitleaks`.
5. `e2e-smoke` (on merge/nightly): `docker compose` full stack + Playwright critical-path suite.
