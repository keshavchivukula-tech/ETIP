# 02 – Software Requirements Specification (SRS)
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Purpose & System Context
This SRS defines the functional and non-functional requirements for **ETIP**, an internal web application built with React/TypeScript (frontend), Python/FastAPI (backend), Celery/Redis (async processing), PostgreSQL (relational DB), Qdrant (vector DB), and S3-compatible object storage (MinIO/S3).

---

## 2. Functional Requirements (FR) by Module

### Module 1: Dashboard
- **FR-1.1:** Display role-tailored summary widgets: active tenders by workflow stage, upcoming submission deadlines (<7 days, <48h alerts), pending review/approval tasks assigned to the signed-in user, and missing-evidence counts.
- **FR-1.2:** Display Bid/No-Bid and Win/Loss KPIs (restricted to non-unit-rate aggregate values for non-commercial roles).
- **FR-1.3:** Surface Knowledge Repository health alerts (e.g., ISO/SOC/partner certifications expiring within 60 days).

### Module 2: Tender and Opportunity Management
- **FR-2.1:** Create, read, update, and archive tender opportunities with fields: `tender_code`, `title`, `client_name`, `solicitation_type` (`RFP`, `RFQ`, `RFI`, `Tender`), `submission_deadline`, `clarification_deadline`, `currency`, `pricing_model`, `ai_policy` (`LOCAL_ONLY` | `COMMERCIAL_ALLOWED`), `assigned_tender_manager_id`, and `status`.
- **FR-2.2:** Enforce controlled workflow state transitions via a state machine (`INTAKE` -> `DOCS_PROCESSED` -> `ANALYSIS_REVIEW` -> `BID_ASSESSMENT` -> `NO_BID` | `PROPOSAL_DRAFTING` -> `COMMERCIAL_PRICING` -> `IN_APPROVAL` -> `APPROVED` -> `SUBMITTED` -> `WON` | `LOST` | `CANCELLED`).

### Module 3: Tender Document Upload and Management
- **FR-3.1:** Support multi-file upload of PDF (native & scanned), DOCX, XLSX, CSV, TXT, and ZIP archives (auto-extracted safely with zip-slip & size checks).
- **FR-3.2:** Compute SHA-256 checksum, detect duplicates, track document category (`MAIN_RFP`, `BOQ`, `ADDENDUM`, `CORRIGENDUM`, `NDA`, `TEMPLATE`), and maintain document versions.
- **FR-3.3:** Support uploading Corrigenda/Addenda post-extraction and triggering delta re-analysis without overwriting already-verified requirements silently (flagging impacted requirements as `NEEDS_REVALIDATION`).

### Module 4: Document Processing and Text Extraction
- **FR-4.1:** Process uploaded files asynchronously via Celery workers using `DocumentParser` adapters: Docling (layout/headings/tables), PyMuPDF (PDF text & page rendering), `python-docx` (Word), `openpyxl` (Excel sheets/cells), and OCR (`Tesseract`/`RapidOCR`) when a PDF page has insufficient selectable text.
- **FR-4.2:** Persist structured extracted blocks with `document_id`, `page_number`, `section_path`, `block_type` (`paragraph`, `table`, `heading`, `list`), and raw/markdown text.
- **FR-4.3:** Index chunks into Qdrant (`tender_chunks`) with payload metadata for trace-back and hybrid retrieval.

### Module 5: RFP Requirement Identification
- **FR-5.1:** Run structured AI extraction over parsed tender sections to identify requirements categorized as: `MANDATORY_ELIGIBILITY`, `TECHNICAL`, `FUNCTIONAL`, `DELIVERY_TIMELINE`, `SLA_SUPPORT`, `SECURITY_COMPLIANCE`, `LEGAL`, and `COMMERCIAL`.
- **FR-5.2:** Every extracted requirement MUST store `source_document_id`, `page_number`, `source_clause_ref`, `verbatim_excerpt`, `mandatory_flag`, and `verification_status` (`AI_SUGGESTED` | `VERIFIED` | `MODIFIED` | `REJECTED` | `MANUALLY_ADDED`).
- **FR-5.3:** Provide a side-by-side verification UI showing extracted requirements alongside the original PDF page/excerpt so reviewers can verify, edit, split, merge, or add requirements manually.

### Module 6: Tender Analysis and Risk Identification
- **FR-6.1:** Generate an executive tender brief (client context, scope summary, key dates, evaluation criteria, submission format) tagged `AI_SUGGESTED` until verified.
- **FR-6.2:** Extract commercial, technical, legal, timeline, and SLA risks with `severity` (`LOW`..`CRITICAL`), `likelihood`, `source_document_id`, `page_number`, and `mitigation_plan`.

### Module 7: Espirit Knowledge Repository
- **FR-7.1:** Maintain structured PostgreSQL entities and associated files for:
  - Company Profile & Corporate Credentials (incorporation, turnover bands, registrations).
  - Services & Technical Capabilities taxonomy.
  - Project Portfolio & Case Studies (client, industry, domain, tech stack, duration, team size, referenceable flag).
  - Technical Skills & Team Profiles (role, grade, skill tags, certifications, availability window—explicitly editable, never fabricated).
  - Previous Proposals & Reusable Boilerplate Sections.
  - Company Policies & Certifications (issue date, `valid_until` expiry date, issuing body, attached PDF).
  - Resource Rate Cards & Commercial Templates (restricted access).
- **FR-7.2:** Automatically chunk and index Knowledge Repository documents into Qdrant (`knowledge_chunks`) with structured metadata filters; support re-indexing on update/archival.

### Module 8: AI-Powered Capability Matching
- **FR-8.1:** For each verified requirement, perform hybrid retrieval (PostgreSQL metadata pre-filters + Qdrant vector search, excluding expired certifications unless flagged).
- **FR-8.2:** Produce structured match records linking `requirement_id` -> `knowledge_item_id` + `knowledge_chunk_id` + `match_level` (`FULL`, `PARTIAL`, `MISSING_EVIDENCE`, `CLARIFICATION_REQUIRED`) + `rationale`.
- **FR-8.3:** Enforce server-side guardrail: if `cited_knowledge_ids` is empty or invalid, force `match_level = MISSING_EVIDENCE` and reject uncited claims.

### Module 9: Bid/No-Bid Assessment
- **FR-9.1:** Evaluate configurable weighted scoring dimensions (e.g., Technical Fit, Domain Experience, Resource Readiness, Commercial Attractiveness, Risk Profile, Client Relationship).
- **FR-9.2:** Evaluate all `MANDATORY_ELIGIBILITY` requirements as hard gates. If any mandatory gate is `NOT_MET`, compute status `DISQUALIFIED_HARD_GATE` and block advancing to `PROPOSAL_DRAFTING`.
- **FR-9.3:** Allow Management Approver override only with mandatory written exception rationale (audited).

### Module 10: Compliance Matrix
- **FR-10.1:** Auto-generate Compliance Matrix rows from verified requirements and capability matches.
- **FR-10.2:** Each row tracks `requirement_code`, `source_ref` (`doc + page`), `compliance_status` (`COMPLIANT`, `PARTIALLY_COMPLIANT`, `COMPLIANT_WITH_CLARIFICATION`, `NON_COMPLIANT`), `evidence_links`, `response_text`, and `reviewer_signoff`.
- **FR-10.3:** Export Compliance Matrix to formatted `.xlsx` (and optionally populate mapped columns in client-supplied `.xlsx` sheets).

### Module 11: Technical Proposal Generation
- **FR-11.1:** Assemble proposal outline from configurable templates or tender-specified TOC.
- **FR-11.2:** Draft section content via LLM strictly conditioned on verified requirements, verified capability matches, and retrieved Knowledge Repository chunks, embedding structured citation markers (`[KR:<id>|p.<n>]`).
- **FR-11.3:** Run post-generation Citation & Grounding Validator before saving draft; flag any unsupported factual assertions for reviewer attention.
- **FR-11.4:** Support inline rich-text/Markdown editing, section versioning, and export to branded `.docx`.

### Module 12: Effort Estimation and Commercial Pricing
- **FR-12.1:** Delivery PM builds a Work Breakdown Structure (WBS) of tasks/phases assigning `role_grade_id`, `location_tier` (onshore/offshore/hybrid), and `estimated_hours` (without viewing unit rates).
- **FR-12.2:** Deterministic Python Commercial Engine computes: `base_cost = sum(hours * cost_rate)`, `sell_price = sum(hours * bill_rate)`, overhead, contingency %, discount %, taxes (e.g., GST), total bid value, and gross margin %.
- **FR-12.3:** Flag gross margin below configurable minimum threshold (`min_margin_pct`) as requiring Management Approver sign-off.
- **FR-12.4:** Support T&M, Fixed Price, Milestone, and BoQ line-item pricing schedules, with versioned snapshots.

### Module 13: Proposal Review and Approval
- **FR-13.1:** Support parallel/sequential approval gates: Technical Review, Delivery Review, Commercial Review, Management Final Approval.
- **FR-13.2:** Reviewers can `APPROVE` or `REQUEST_CHANGES` with anchored comments linked to specific requirements, compliance rows, proposal sections, or pricing versions.
- **FR-13.3:** Final Management Approval freezes the proposal and commercial snapshot (`is_locked = true`). Any post-approval edit creates a new revision and invalidates prior approvals.

### Module 14: Submission Package Management
- **FR-14.1:** Maintain a tender-specific Submission Checklist (mandatory forms, signed declarations, valid certificates, Compliance Matrix `.xlsx`, Technical Proposal `.docx`/`.pdf`, Commercial BoQ).
- **FR-14.2:** Compile and download a timestamped submission `.zip` package with a manifest file (`manifest.json` / summary PDF).
- **FR-14.3:** Record manual submission metadata (`submitted_at`, `submitted_by`, `portal_or_channel`, `acknowledgement_ref`).

### Module 15: Tender History and Reporting
- **FR-15.1:** Searchable archive of all past tenders with filters (client, domain, outcome, date range, bid manager, value band).
- **FR-15.2:** Record outcome (`WON`, `LOST`, `NO_BID`, `CANCELLED`), competitor/loss reason codes, and structured lessons learned (optionally promoted to Knowledge Repository).
- **FR-15.3:** Export management reports (CSV/PDF) for pipeline conversion, win rate, and turnaround metrics.

### Module 16: User and Role Management
- **FR-16.1:** Admin CRUD for users, role assignments (1 or more of the 6 system roles), activation/deactivation, and password resets.

### Module 17: AI Provider and System Configuration
- **FR-17.1:** Admin UI/API to configure LLM providers (OpenAI, Anthropic, Gemini, Ollama local endpoint, custom OpenAI-compatible gateway), embedding providers, and task-level model routing (extraction vs. matching vs. drafting).
- **FR-17.2:** Manage configurable Bid/No-Bid criteria & weights, tax rules, currency rates, margin thresholds, and proposal templates.

### Module 18: Audit Logs and AI Usage Monitoring
- **FR-18.1:** Immutable audit log viewer filterable by user, role, tender, action type, entity, and date range, showing `before_state` / `after_state` diffs (with encrypted secrets masked).
- **FR-18.2:** AI Usage dashboard showing requests, input/output tokens, latency, failure rate, and estimated cost per tender, task type, and provider.

---

## 3. Non-Functional Requirements (NFR)
- **NFR-01 (Performance):** Standard API reads < 300ms (p95); document ingestion and AI extraction execute asynchronously with live job status polling/SSE updates.
- **NFR-02 (Scalability & Reliability):** Support 15+ concurrent users, multi-hundred-page PDFs (up to 100 MB per file / 500 MB per tender bundle), Celery retry with exponential backoff and idempotent task keys.
- **NFR-03 (Availability & Backup):** Daily automated PostgreSQL + Qdrant snapshot + Object Storage backup with tested RPO <= 24h and RTO <= 4h.
- **NFR-04 (Security):** TLS 1.2+, RBAC on every endpoint, field-level commercial redaction, Argon2id password hashing, envelope-encrypted provider secrets, magic-byte file checks.
- **NFR-05 (Maintainability & Portability):** Provider-agnostic Python interfaces for LLM, Embeddings, Vector Store, Parser/OCR, Storage, and Auth; >= 80% backend unit test coverage on core business/commercial logic.
- **NFR-06 (Observability):** Structured JSON logs with `correlation_id`, health/readiness endpoints (`/health/live`, `/health/ready`), and Prometheus-compatible metrics.
