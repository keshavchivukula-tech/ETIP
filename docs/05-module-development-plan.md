# 05 – Module-Wise Development Plan
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Engineering Delivery Principles
- **Incremental Vertical Slices:** Each module is implemented on a GitHub feature branch (`feat/mod-<num>-<slug>`), includes Alembic migrations (if schema changes), backend unit/integration tests, frontend React views, OpenAPI docs, and passes CI security/lint checks before PR merge to `main`.
- **No Big-Bang Code Dump:** Modules are delivered and verified in dependency order across 5 implementation waves (Phases 2–6).

---

## 2. Implementation Phases & Module Mapping

### Wave 1 (Phase 2): Platform Foundation, Security & Observability
| Order | Module | Branch | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Core Scaffold & Infra** | `feat/core-scaffold` | Monorepo (`backend/`, `frontend/`, `docker-compose.yml`), Alembic setup, Redis/Celery wiring, MinIO & Qdrant clients, GitHub CI (`ruff`, `mypy`, `pytest`, `eslint`, `trivy`, `pip-audit`) | `docker compose up` starts healthy stack; CI green on empty health endpoints |
| **2** | **Mod 16: User & Role Management** | `feat/mod-16-iam-rbac` | `AuthProvider` (JWT + Argon2id), 6-role RBAC dependency guards, user admin CRUD, login/refresh/logout | RBAC matrix tests pass 100%; unauthorized calls return `403` |
| **3** | **Mod 18: Audit Logs & AI Telemetry** | `feat/mod-18-audit-telemetry` | Append-only `audit_logs` service/middleware, `ai_usage_logs` recorder, Admin/Approver viewer UI | All auth & CRUD mutations emit immutable audit rows; DB trigger blocks updates/deletes |
| **4** | **Mod 17: AI Provider & System Config** | `feat/mod-17-ai-system-config` | Encrypted AI provider CRUD (OpenAI, Anthropic, Gemini, Ollama), `LLMGateway` with `LOCAL_ONLY` policy guard, task routing, configurable scoring weights & tax/margin configs | Connection test passes for configured providers; `LOCAL_ONLY` blocks cloud calls |

### Wave 2 (Phase 3): Knowledge Repository & Tender Document Pipeline
| Order | Module | Branch | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **5** | **Mod 7: Espirit Knowledge Repository** | `feat/mod-07-knowledge-repo` | Structured CRUD (Company Profile, Services, Case Studies, Team Skills, Policies/Certs with expiry alerts, restricted Rate Cards) + Qdrant `knowledge_chunks` async indexing | Filtered hybrid search returns cited chunks; rate cards hidden from unauthorized roles |
| **6** | **Mod 2: Tender & Opportunity Mgmt** | `feat/mod-02-tenders` | Tender CRUD, metadata, state machine validator, owner assignment, lifecycle timeline | Invalid state transitions blocked with `409 Conflict` |
| **7** | **Mod 3 & 4: Upload, Parsing & OCR** | `feat/mod-03-04-doc-pipeline` | Multi-file upload (magic-byte/zip-slip checks), MinIO storage, Celery pipeline (Docling, PyMuPDF, `python-docx`, `openpyxl`, RapidOCR/Tesseract), page block persistence, `tender_chunks` Qdrant indexing, side-by-side PDF preview endpoint | Native PDF, scanned PDF, DOCX, and XLSX extract with accurate `page_number` and pass status polling |

### Wave 3 (Phase 4): Tender Intelligence, Matching & Qualification
| Order | Module | Branch | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **8** | **Mod 5: RFP Requirement ID** | `feat/mod-05-requirements` | Section-by-section AI extraction with mandatory doc+page citations, verification UI (Verify/Edit/Split/Merge/Reject/Add), Corrigendum `needs_revalidation` flagging | 100% extracted reqs have `source_document_id` + `page_number`; Golden RFP eval >= target recall |
| **9** | **Mod 6: Tender Analysis & Risk ID** | `feat/mod-06-risk-analysis` | Executive brief generator + Risk Register (severity/likelihood/mitigation) with human verification | Brief and risks require human verification before lock |
| **10** | **Mod 8: AI Capability Matching** | `feat/mod-08-capability-match` | Hybrid PG+Qdrant matcher, server-side Grounding Validator forcing `MISSING_EVIDENCE` when uncited, reviewer verification UI | Zero uncited `FULL`/`PARTIAL` matches possible at API/DB layer |
| **11** | **Mod 9: Bid/No-Bid Assessment** | `feat/mod-09-bid-nobid` | Configurable weighted scoring engine + hard mandatory eligibility gate evaluator + Management Approver exception workflow | Failed mandatory req blocks `PROPOSAL_DRAFTING` unless audited exception approved |

### Wave 4 (Phase 5): Compliance, Drafting & Deterministic Commercials
| Order | Module | Branch | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **12** | **Mod 10: Compliance Matrix** | `feat/mod-10-compliance-matrix` | Auto-seeded matrix from verified reqs + matches, inline editing, reviewer sign-off, formatted `.xlsx` export & client sheet mapper | All verified reqs represented; `.xlsx` export preserves citations & statuses |
| **13** | **Mod 11: Technical Proposal Gen** | `feat/mod-11-proposal-gen` | Template-based TOC & section drafting grounded strictly in verified matches/KR chunks, citation chips `[KR:<id>]`, anti-hallucination validator, branded `.docx` export | Uncited factual claims flagged; `.docx` renders clean headings, tables & citations |
| **14** | **Mod 12: Effort & Commercial Pricing** | `feat/mod-12-commercials` | Delivery PM WBS effort screen (rate-blind) + Commercial Reviewer deterministic pricing engine (`Decimal`), multi-model/currency/tax/margin alerts, snapshot versioning | 100% unit test coverage on pricing math; Delivery PM & Tech Reviewer receive `403`/redacted responses on rates |

### Wave 5 (Phase 6): Governance, Submission, Reporting & Hardening
| Order | Module | Branch | Scope & Key Deliverables | Exit Criteria |
| :---: | :--- | :--- | :--- | :--- |
| **15** | **Mod 13: Proposal Review & Approval** | `feat/mod-13-approvals` | Multi-stage sign-off workflow (Tech, Delivery, Commercial, Mgmt Final), anchored review comments, version freeze on final approval | Post-approval edit forces revision bump & re-approval |
| **16** | **Mod 14: Submission Package Mgmt** | `feat/mod-14-submission-pkg` | Pre-submission checklist validator, compiled `.zip` + `manifest.json` generator, manual submission recording | Cannot generate final package without required approvals; zero auto-submit capability |
| **17** | **Mod 1 & 15: Dashboard, History & Reports** | `feat/mod-01-15-dashboard-reports` | Role-scoped operational dashboard, searchable archive, Won/Lost/No-Bid outcome capture, lessons learned promotion, CSV/PDF reports | Role-based KPI scoping verified; full lifecycle E2E test passes |

---

## 3. Cross-Module Dependency Graph

```mermaid
flowchart LR
    M16["Mod 16: IAM/RBAC"] --> M18["Mod 18: Audit"]
    M18 --> M17["Mod 17: AI & Config"]
    M17 --> M7["Mod 7: Knowledge Repo"]
    M17 --> M2["Mod 2: Tenders"]
    M2 --> M34["Mod 3 & 4: Upload/OCR"]
    M34 --> M5["Mod 5: Req ID"]
    M34 --> M6["Mod 6: Risk ID"]
    M5 & M7 --> M8["Mod 8: Capability Match"]
    M5 & M6 & M8 --> M9["Mod 9: Bid/No-Bid"]
    M9 --> M10["Mod 10: Compliance Matrix"]
    M8 & M9 --> M11["Mod 11: Proposal Gen"]
    M9 & M7 --> M12["Mod 12: Effort & Commercials"]
    M10 & M11 & M12 --> M13["Mod 13: Review & Approval"]
    M13 --> M14["Mod 14: Submission Pkg"]
    M14 --> M15["Mod 15: History & Reports"]
    M2 & M13 & M15 --> M1["Mod 1: Dashboard"]
```
