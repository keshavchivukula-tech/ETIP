# 04 – Database & Storage Architecture
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Storage Engine Responsibilities

| Store | Purpose | Source of Truth For |
| :--- | :--- | :--- |
| **PostgreSQL 16** | ACID transactional store | Users, RBAC, tenders, documents metadata, parsed blocks, requirements, risks, capability matches, Knowledge Repo structured entities, Bid/No-Bid scores, compliance matrix, proposals, WBS, **rate cards & commercial snapshots**, approvals, submission checklists, audit logs, AI telemetry |
| **Qdrant** | Dense/hybrid vector index | Semantic embeddings of `tender_chunks` and `knowledge_chunks` linked by UUIDs to PostgreSQL records |
| **Object Storage (MinIO/S3)** | Binary blob store | Original uploaded RFPs, OCR overlays, Knowledge Repo files (cert PDFs, CVs, past proposals), generated DOCX/XLSX/ZIP packages |
| **Redis 7** | Ephemeral broker/cache | Celery task queues, task progress state, rate-limiting counters, short-lived JWT revocation blacklist |

---

## 2. Entity-Relationship Diagram (PostgreSQL Core)

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : has
    ROLES ||--o{ USER_ROLES : maps
    TENDERS ||--o{ TENDER_DOCUMENTS : owns
    TENDER_DOCUMENTS ||--o{ DOCUMENT_BLOCKS : parsed_into
    TENDERS ||--o{ TENDER_REQUIREMENTS : has
    DOCUMENT_BLOCKS ||--o{ TENDER_REQUIREMENTS : evidences
    TENDERS ||--o{ TENDER_RISKS : has
    TENDERS ||--o{ BID_ASSESSMENTS : evaluated_by
    BID_ASSESSMENTS ||--o{ BID_SCORE_ITEMS : scores
    TENDERS ||--o{ COMPLIANCE_ITEMS : tracks
    TENDERS ||--o{ PROPOSAL_VERSIONS : drafts
    PROPOSAL_VERSIONS ||--o{ PROPOSAL_SECTIONS : contains
    TENDERS ||--o{ WBS_EFFORT_ITEMS : estimates
    TENDERS ||--o{ COMMERCIAL_SNAPSHOTS : prices
    COMMERCIAL_SNAPSHOTS ||--o{ COMMERCIAL_LINE_ITEMS : breaks_down
    RATE_CARDS ||--o{ RATE_CARD_ITEMS : defines
    RATE_CARD_ITEMS ||--o{ COMMERCIAL_LINE_ITEMS : applied_to
    TENDERS ||--o{ APPROVAL_REQUESTS : requires
    TENDERS ||--o{ SUBMISSION_PACKAGES : exports
    KNOWLEDGE_ITEMS ||--o{ KNOWLEDGE_FILES : attaches
    TENDER_REQUIREMENTS ||--o{ CAPABILITY_MATCHES : matched_with
    KNOWLEDGE_ITEMS ||--o{ CAPABILITY_MATCHES : supports
```

---

## 3. PostgreSQL Logical Schema Design

All tables include standard audit columns: `id (UUID PK)`, `created_at (TIMESTAMPTZ)`, `updated_at (TIMESTAMPTZ)`, `created_by (UUID FK -> users)`. Transactional entities use soft deletion (`deleted_at TIMESTAMPTZ NULL`) except immutable log tables.

### 3.1 Identity, Config & Governance
1. **`users`**: `id`, `email (UNIQUE)`, `full_name`, `password_hash` (Argon2id), `is_active`, `mfa_enabled`, `last_login_at`.
2. **`roles`**: `id`, `code` (`ADMIN`, `TENDER_MANAGER`, `TECH_REVIEWER`, `DELIVERY_PM`, `COMMERCIAL_REVIEWER`, `MGMT_APPROVER`), `name`, `description`.
3. **`user_roles`**: `user_id (FK)`, `role_id (FK)`, PK `(user_id, role_id)`.
4. **`ai_providers`**: `id`, `name`, `provider_type` (`OPENAI`, `ANTHROPIC`, `GEMINI`, `OLLAMA`, `OPENAI_COMPATIBLE`), `base_url`, `encrypted_api_key` (BYTEA/TEXT Fernet-encrypted), `is_local (BOOLEAN)`, `is_active`, `models_json (JSONB)`.
5. **`ai_task_routes`**: `id`, `task_type` (`EXTRACTION`, `RISK_ANALYSIS`, `CAPABILITY_MATCH`, `PROPOSAL_DRAFT`, `EMBEDDING`), `primary_provider_id`, `primary_model`, `fallback_provider_id`, `temperature`, `max_tokens`.
6. **`system_configs`**: `key (PK)`, `value_json (JSONB)`, `description`, `is_secret (BOOLEAN)`. Stores configurable scoring criteria/weights, tax profiles, min margin thresholds, currency FX defaults.
7. **`audit_logs` (Append-Only)**: `id (BIGSERIAL/UUID)`, `occurred_at`, `actor_user_id`, `actor_roles (TEXT[])`, `action`, `entity_type`, `entity_id`, `tender_id (nullable)`, `before_json (JSONB)`, `after_json (JSONB)`, `ip_address`, `correlation_id`. *(DB trigger/permission blocks UPDATE and DELETE).*
8. **`ai_usage_logs` (Append-Only)**: `id`, `occurred_at`, `tender_id`, `user_id`, `task_type`, `provider_id`, `model_name`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `estimated_cost_usd`, `status`, `error_code`.

### 3.2 Tenders & Document Processing
9. **`tenders`**: `id`, `tender_code (UNIQUE)`, `title`, `client_name`, `client_sector`, `solicitation_type`, `status` (enum), `ai_policy` (`LOCAL_ONLY` | `COMMERCIAL_ALLOWED`), `submission_deadline`, `clarification_deadline`, `currency`, `pricing_model`, `assigned_tm_id (FK)`, `outcome` (`WON`, `LOST`, `NO_BID`, `CANCELLED`, `NULL`), `outcome_notes`, `estimated_value_band`.
10. **`tender_documents`**: `id`, `tender_id (FK)`, `filename`, `mime_type`, `file_size_bytes`, `sha256_hash`, `storage_key`, `doc_category`, `version_no`, `parent_doc_id (nullable)`, `parse_status` (`QUEUED`, `PROCESSING`, `COMPLETED`, `FAILED`), `page_count`, `ocr_pages_count`, `parse_error`.
11. **`document_blocks`**: `id`, `document_id (FK)`, `tender_id (FK)`, `page_number`, `section_path`, `block_order`, `block_type`, `content_text`, `content_md`, `qdrant_point_id (UUID)`.
    - *Index:* `(tender_id, document_id, page_number)`.

### 3.3 Requirements, Risks, Matching & Bid/No-Bid
12. **`tender_requirements`**: `id`, `tender_id (FK)`, `req_code` (e.g., `REQ-001`), `category`, `is_mandatory (BOOLEAN)`, `title`, `description`, `source_document_id (FK)`, `source_page_number`, `source_clause_ref`, `verbatim_excerpt`, `verification_status` (`AI_SUGGESTED`, `VERIFIED`, `MODIFIED`, `REJECTED`, `MANUALLY_ADDED`), `needs_revalidation (BOOLEAN)`, `verified_by`, `verified_at`.
13. **`tender_risks`**: `id`, `tender_id (FK)`, `category`, `title`, `description`, `severity`, `likelihood`, `source_document_id (FK)`, `source_page_number`, `mitigation_plan`, `verification_status`, `verified_by`.
14. **`bid_assessments`**: `id`, `tender_id (FK)`, `version_no`, `weighted_score (NUMERIC(5,2))`, `hard_gate_passed (BOOLEAN)`, `failed_mandatory_count`, `recommendation` (`GO`, `NO_GO`, `CONDITIONAL`), `decision` (`PENDING`, `APPROVED_BID`, `NO_BID`, `EXCEPTION_APPROVED`), `exception_justification`, `decided_by`, `decided_at`.
15. **`bid_score_items`**: `id`, `assessment_id (FK)`, `criterion_code`, `criterion_name`, `weight_pct`, `raw_score (0..10)`, `weighted_value`, `rationale`.

### 3.4 Espirit Knowledge Repository
16. **`knowledge_items`**: `id`, `item_type` (`COMPANY_PROFILE`, `SERVICE_CAPABILITY`, `CASE_STUDY`, `POLICY_CERT`, `PAST_PROPOSAL`, `BOILERPLATE`), `title`, `summary`, `domain_tags (TEXT[])`, `tech_tags (TEXT[])`, `metadata_json (JSONB)`, `valid_from`, `valid_until`, `is_referenceable (BOOLEAN)`, `confidentiality_level`, `status` (`ACTIVE`, `ARCHIVED`).
17. **`knowledge_files`**: `id`, `knowledge_item_id (FK)`, `filename`, `mime_type`, `sha256_hash`, `storage_key`, `index_status` (`QUEUED`, `INDEXED`, `FAILED`), `chunk_count`.
18. **`resource_profiles`**: `id`, `display_name`, `role_title`, `grade_code`, `skills (TEXT[])`, `certifications (TEXT[])`, `experience_years`, `availability_status`, `available_from`, `cv_knowledge_item_id (FK nullable)`. *(Note: Does NOT store salary/rate data).*
19. **`capability_matches`**: `id`, `tender_id (FK)`, `requirement_id (FK)`, `match_level` (`FULL`, `PARTIAL`, `MISSING_EVIDENCE`, `CLARIFICATION_REQUIRED`), `primary_knowledge_item_id (FK nullable)`, `cited_chunk_ids (UUID[])`, `rationale`, `gap_description`, `verification_status`, `verified_by`.

### 3.5 Proposal & Compliance
20. **`compliance_items`**: `id`, `tender_id (FK)`, `requirement_id (FK UNIQUE per tender)`, `compliance_status` (`COMPLIANT`, `PARTIALLY_COMPLIANT`, `COMPLIANT_WITH_CLARIFICATION`, `NON_COMPLIANT`), `response_text`, `evidence_refs_json (JSONB)`, `owner_user_id`, `signed_off_by`, `signed_off_at`.
21. **`proposal_versions`**: `id`, `tender_id (FK)`, `version_no`, `title`, `template_id`, `is_locked (BOOLEAN)`, `locked_at`, `locked_by`.
22. **`proposal_sections`**: `id`, `proposal_version_id (FK)`, `parent_section_id (nullable)`, `section_order`, `section_title`, `content_md`, `citations_json (JSONB)`, `grounding_status` (`PASSED`, `WARNINGS`, `UNVERIFIED`), `review_status`, `reviewed_by`.

### 3.6 Effort Estimation & Restricted Commercials (Isolated Logical Schema / Permissions)
23. **`rate_cards`** *(Restricted)*: `id`, `name`, `currency`, `effective_from`, `effective_to`, `is_active`.
24. **`rate_card_items`** *(Restricted)*: `id`, `rate_card_id (FK)`, `role_grade_code`, `location_tier` (`OFFSHORE`, `ONSHORE`, `HYBRID`), `hourly_cost_rate (NUMERIC(12,2))`, `hourly_bill_rate (NUMERIC(12,2))`.
25. **`wbs_effort_items`** *(Visible to Delivery PM without rates)*: `id`, `tender_id (FK)`, `phase_name`, `task_name`, `role_grade_code`, `location_tier`, `estimated_hours (NUMERIC(10,2))`, `assumptions`, `created_by`.
26. **`commercial_snapshots`** *(Restricted)*: `id`, `tender_id (FK)`, `version_no`, `rate_card_id (FK)`, `pricing_model`, `currency`, `fx_rate_to_base`, `total_hours`, `total_internal_cost`, `gross_sell_price`, `overhead_amount`, `contingency_amount`, `discount_amount`, `net_sell_price`, `tax_amount`, `total_bid_value`, `gross_margin_pct`, `below_margin_threshold (BOOLEAN)`, `is_locked (BOOLEAN)`.
27. **`commercial_line_items`** *(Restricted)*: `id`, `snapshot_id (FK)`, `wbs_item_id (FK nullable)`, `description`, `quantity_hours`, `applied_cost_rate`, `applied_bill_rate`, `line_cost`, `line_sell`.

### 3.7 Approvals & Submission Packages
28. **`approval_requests`**: `id`, `tender_id (FK)`, `stage` (`BID_NO_BID`, `TECHNICAL`, `DELIVERY`, `COMMERCIAL`, `MANAGEMENT_FINAL`), `proposal_version_id (FK nullable)`, `commercial_snapshot_id (FK nullable)`, `status` (`PENDING`, `APPROVED`, `CHANGES_REQUESTED`, `REJECTED`), `assigned_role`, `decided_by`, `decided_at`, `comments`.
29. **`review_comments`**: `id`, `tender_id (FK)`, `target_type` (`REQUIREMENT`, `COMPLIANCE`, `PROPOSAL_SECTION`, `COMMERCIAL`), `target_id (UUID)`, `author_id`, `body`, `is_resolved`.
30. **`submission_packages`**: `id`, `tender_id (FK)`, `version_no`, `checklist_json (JSONB)`, `bundle_storage_key`, `manifest_json (JSONB)`, `submitted_at`, `submitted_by`, `submission_channel`, `acknowledgement_ref`.

---

## 4. Qdrant Vector Database Design

### Embedding Dimension Isolation Rule
Because switching embedding models changes vector dimensions (e.g., 768 vs 1024 vs 1536), Qdrant collection names are suffixed by active embedding profile (e.g., `tender_chunks_v1_1024`, `knowledge_chunks_v1_1024`) with an active alias (`tender_chunks`, `knowledge_chunks`) so re-indexing can happen zero-downtime in the background before swapping aliases.

### Collections & Indexed Payloads
1. **`tender_chunks`**:
   - Distance: `Cosine`
   - Payload indexes: `tender_id (keyword)`, `document_id (keyword)`, `page_number (integer)`, `doc_category (keyword)`
   - Stored payload: `block_ids[]`, `section_path`, `text`
2. **`knowledge_chunks`**:
   - Distance: `Cosine`
   - Payload indexes: `knowledge_item_id (keyword)`, `item_type (keyword)`, `domain_tags (keyword[])`, `tech_tags (keyword[])`, `valid_until_ts (integer)`, `confidentiality_level (keyword)`
   - Stored payload: `knowledge_file_id`, `page_number`, `section_path`, `text`

---

## 5. Object Storage (MinIO / S3) Key Layout
```text
etip-storage/
├── tenders/{tender_id}/
│   ├── raw/{document_id}_{sanitized_filename}
│   ├── derived/{document_id}/ocr.pdf
│   └── packages/{package_id}/submission_bundle_v{n}.zip
└── knowledge/{knowledge_item_id}/
    └── {file_id}_{sanitized_filename}
```

---

## 6. Migration & Retention Policy
- **Migrations:** Managed strictly via **Alembic** (`alembic/versions/`). CI verifies `alembic check` (no un-migrated model drift) and tests upgrade/downgrade paths.
- **Retention:** Approved proposals, commercial snapshots, submission packages, and `audit_logs` are immutable and retained indefinitely for institutional history and compliance.
