# 03 – System Architecture
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Architectural Style & Principles
ETIP is architected as a **Modular Monolith** (Clean / Hexagonal Architecture) backed by **asynchronous worker queues**. This balances strict domain boundaries and swappable infrastructure adapters with low operational complexity suited for 5–15 internal users.

### Core Design Principles
1. **Domain Isolation:** Business rules (workflow state machine, hard eligibility gates, deterministic pricing, anti-hallucination validators) live in pure Python domain/service layers independent of FastAPI or SQLAlchemy transport details.
2. **Ports & Adapters (Hexagonal):** External capabilities (LLMs, Embeddings, Vector DB, Document Parsers, OCR, Object Storage, Auth) are hidden behind Python `Protocol`/ABC interfaces.
3. **Policy-Driven AI Routing:** Every AI invocation passes through `LLMGateway`, which enforces the tender's `ai_policy` (`LOCAL_ONLY` vs `COMMERCIAL_ALLOWED`), redacts restricted commercial fields, logs token/cost telemetry, and validates structured JSON schemas.
4. **Evidence Traceability End-to-End:** Document page numbers and Qdrant chunk IDs flow from ingestion -> requirement extraction -> capability matching -> compliance matrix -> proposal citations -> DOCX export.

---

## 2. Logical Component Architecture

```mermaid
flowchart TB
    subgraph FE["Frontend SPA (React + TypeScript)"]
        Router["TanStack Router + RBAC Guards"]
        Store["TanStack Query Cache"]
        PDFView["Side-by-Side PDF & Citation Viewer"]
    end

    subgraph API["FastAPI Backend (Modular Monolith)"]
        AuthMW["Auth & RBAC Middleware"]
        Routers["REST Routers (v1)"]
        Services["Domain Services"]
        Pricing["Deterministic Commercial Engine"]
        State["Tender Workflow State Machine"]
        Validator["Citation & Grounding Validator"]
        Ports["Abstract Ports (LLM, Embed, Parser, Vector, Blob)"]
    end

    subgraph Workers["Celery Async Workers"]
        IngestQ["Queue: ingestion (Docling / PyMuPDF / OCR)"]
        AIQ["Queue: ai_tasks (Extract / Match / Draft)"]
        ExportQ["Queue: exports (DOCX / XLSX / ZIP)"]
        Beat["Celery Beat (Cert Expiry & Deadline Alerts)"]
    end

    subgraph Infra["Infrastructure & Adapters"]
        PG[("PostgreSQL 16")]
        Qdrant[("Qdrant Vector DB")]
        Redis[("Redis 7")]
        MinIO[("MinIO / S3 Object Store")]
        Ollama["Ollama (Local LLM / Embed)"]
        ExtLLM["Commercial LLM APIs (OpenAI / Anthropic / Gemini)"]
    end

    FE --> AuthMW --> Routers --> Services
    Services --> Pricing & State & Validator & Ports
    Services --> PG
    Services --> Redis
    Redis --> IngestQ & AIQ & ExportQ & Beat
    IngestQ & AIQ & ExportQ --> Ports
    Ports --> Qdrant & MinIO & Ollama & ExtLLM
```

---

## 3. Backend Module Structure (`backend/app/`)

```text
backend/app/
├── core/                  # Config (Pydantic Settings), logging, crypto, exceptions
├── db/                    # SQLAlchemy async session, base models, Alembic migrations
├── ports/                 # Abstract interfaces: LLMProvider, EmbeddingProvider, VectorStore, DocumentParser, BlobStorage, AuthProvider
├── adapters/
│   ├── llm/               # openai_adapter.py, anthropic_adapter.py, gemini_adapter.py, ollama_adapter.py, router.py
│   ├── embeddings/        # local_st_adapter.py, ollama_embed.py, api_embed.py
│   ├── parsers/           # docling_parser.py, pymupdf_parser.py, docx_parser.py, xlsx_parser.py, ocr_adapter.py
│   ├── vector/            # qdrant_store.py
│   ├── storage/           # s3_minio_storage.py
│   └── auth/              # local_jwt_auth.py, oidc_stub.py
├── modules/
│   ├── iam/               # Users, roles, RBAC dependencies (Mod 16)
│   ├── config/            # AI providers, scoring weights, tax/margin settings (Mod 17)
│   ├── audit/             # Append-only audit logs, AI usage telemetry (Mod 18)
│   ├── tenders/           # Opportunities, lifecycle state machine, docs upload (Mod 1, 2, 3, 4)
│   ├── analysis/          # Requirement ID, risk analysis, Bid/No-Bid gate (Mod 5, 6, 9)
│   ├── knowledge/         # Espirit Knowledge Repository + indexing (Mod 7)
│   ├── matching/          # Hybrid RAG capability matching + grounding validator (Mod 8)
│   ├── proposal/          # Compliance Matrix, Proposal Drafting, DOCX/XLSX export (Mod 10, 11)
│   ├── commercial/        # WBS effort estimation + Deterministic Pricing Engine (Mod 12)
│   ├── approval/          # Review threads, multi-role sign-off, version lock (Mod 13)
│   ├── submission/        # Checklist, ZIP packaging, history & reports (Mod 14, 15)
└── workers/               # Celery app, task definitions, retry & dead-letter policies
```

---

## 4. Document Processing & Hybrid RAG Pipeline

### 4.1 Ingestion Pipeline (Module 4)
1. **Upload & Validation:** API validates MIME type + magic bytes + file size, computes SHA-256, stores raw artifact in Object Storage (`tenders/{tender_id}/raw/{doc_id}_{filename}`), and dispatches `process_tender_document` Celery task.
2. **Format Routing:**
   - **Native PDF:** PyMuPDF checks text density per page (`chars_per_page`). Pages with selectable text use **Docling** (primary layout, heading hierarchy, and Markdown/JSON table extraction) + PyMuPDF page coordinate mapping. Pages below threshold trigger **OCR** (`RapidOCR` / `Tesseract`) at 300 DPI.
   - **DOCX:** `python-docx` / Docling preserving heading levels, paragraphs, and tables.
   - **XLSX:** `openpyxl` extracting sheet names, cell coordinates (`Sheet1!B14`), headers, and formulas/values.
3. **Structured Block Persistence:** Extracted blocks are stored in `document_blocks` (PostgreSQL) with `document_id`, `page_number`, `section_path`, `block_type`, and `content_md`.
4. **Parent-Child Chunking & Qdrant Indexing:**
   - Logical sections (~500–800 tokens with 100-token overlap, keeping tables intact where possible) are embedded via `EmbeddingProvider` and upserted to Qdrant `tender_chunks`.

### 4.2 Hybrid Retrieval & Anti-Hallucination Grounding (Modules 5, 8, 11)
```mermaid
sequenceDiagram
    participant Rev as Reviewer / Service
    participant Match as Capability Matcher
    participant PG as PostgreSQL
    participant QD as Qdrant (knowledge_chunks)
    participant LLM as LLMGateway (Policy-Checked)
    participant Val as Grounding Validator

    Rev->>Match: Match Requirement R-042
    Match->>PG: Query active Knowledge Items (cert valid_until > today, domain tags)
    PG-->>Match: Eligible knowledge_item_ids
    Match->>QD: Semantic search (filter: knowledge_item_id IN eligible_ids)
    QD-->>Match: Top-K evidence chunks with scores & doc/page metadata
    Match->>LLM: Structured prompt (Req R-042 + retrieved chunks ONLY)
    LLM-->>Match: JSON {match_level, cited_chunk_ids[], gap_notes, draft_claim}
    Match->>Val: Verify all cited_chunk_ids exist in retrieved set & DB
    alt Invalid or empty citations on FULL/PARTIAL claim
        Val-->>Match: Downgrade to MISSING_EVIDENCE / flag validation error
    else Citations valid
        Val-->>PG: Save CapabilityMatch (status=AI_SUGGESTED)
    end
```

---

## 5. Deterministic Commercial Engine (Module 12)
To satisfy **BR-08** and **BR-09**:
- **Zero AI Involvement:** The commercial service never invokes an LLM for arithmetic, unit extensions, discounts, tax rates, or margins.
- **Inputs:**
  - `WBSLineItems` entered by Delivery PM (`role_grade_id`, `location_tier`, `hours`, `phase`).
  - `RateCardEntries` fetched server-side (`cost_rate`, `bill_rate`, `currency`)—invisible to Delivery PM.
  - `PricingConfig` (`overhead_pct`, `contingency_pct`, `discount_pct`, `tax_profile_id`, `fx_rate_snapshot`).
- **Decimal Precision:** Uses Python `decimal.Decimal` (`ROUND_HALF_UP`, 2 decimal places for currency outputs, 4 for FX).
- **Outputs:** Immutable `CommercialSnapshot` storing line-level and summary figures (`total_cost`, `gross_sell`, `discount_amount`, `net_sell`, `tax_amount`, `total_bid_value`, `gross_margin_amount`, `gross_margin_pct`, `below_margin_threshold`).

---

## 6. AI Provider Governance & `ai_policy` Enforcement
- Every tender carries `ai_policy` (`LOCAL_ONLY` or `COMMERCIAL_ALLOWED`).
- Admin configures task routes in Module 17 (e.g., `requirement_extraction` -> `claude-3-7-sonnet` or `ollama/qwen2.5:32b`).
- If `tender.ai_policy == LOCAL_ONLY`, `LLMGateway` **hard-blocks** any provider whose `is_local == False` and routes exclusively to the configured local Ollama/vLLM model (raising a clear configuration error if no local model is configured, never silently falling back to a cloud API).
- Every call records an `ai_usage_logs` row with `tender_id`, `user_id`, `task_type`, `provider_id`, `model_name`, `input_tokens`, `output_tokens`, `latency_ms`, `estimated_cost_usd`, and `status`.
