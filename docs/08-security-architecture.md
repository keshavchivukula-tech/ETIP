# 08 – Security Architecture
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Security Objectives
ETIP processes confidential client RFPs, internal company capabilities, employee CVs, and restricted financial rate cards/margins. The security architecture enforces **defense-in-depth**, **least privilege**, **AI data-residency isolation**, and **non-repudiation**.

---

## 2. Authentication & Session Security
- **Password Storage:** Argon2id (`time_cost=3`, `memory_cost=65536`, `parallelism=4`) via `argon2-cffi`. Minimum password complexity enforced.
- **Token Lifecycle:**
  - Short-lived JWT Access Token (15 minutes, `HS256`/`RS256`, signed with env secret) sent in `Authorization: Bearer`.
  - Rotating Refresh Token (7 days) stored in `HttpOnly; Secure; SameSite=Lax` cookie; family revocation on reuse detection.
  - Logout blacklists active JWT `jti` in Redis until expiry.
- **Brute-Force Protection:** Redis sliding-window rate limiter on `/auth/login` (e.g., 5 attempts / 15 min per IP+email).
- **SSO Readiness:** Encapsulated behind `AuthProvider` port so OIDC (Microsoft Entra ID / Google Workspace) can replace or augment password login without refactoring routes.

---

## 3. Authorization & Commercial Data Isolation
- **Deny-by-Default RBAC:** Every FastAPI route requires explicit `Depends(require_roles(...))` or `Depends(require_permission(...))`.
- **Object & Field-Level Isolation:**
  - Commercial endpoints (`/rate-cards`, `/commercials/*`) verify `COMMERCIAL_REVIEWER`, `MGMT_APPROVER`, or `ADMIN` (config) at router AND service layers.
  - `TenderManager` requests to `/commercials/snapshots` receive a dedicated `CommercialSummaryDTO` stripped of `hourly_cost_rate`, `hourly_bill_rate`, `total_internal_cost`, and `gross_margin_pct`.
  - `DeliveryPM` interacts strictly with `wbs_effort_items` (`estimated_hours`, `role_grade_code`) with zero join to `rate_card_items`.
- **RAG Vector Isolation:** Rate cards and commercial templates are **never indexed into Qdrant**, preventing accidental semantic leakage of unit rates into technical proposal prompts.

---

## 4. AI Security, Data Residency & Prompt-Injection Defense
1. **Per-Tender `ai_policy` Enforcement:**
   - Tenders marked `LOCAL_ONLY` reject any `LLMProvider` or `EmbeddingProvider` where `is_local == False`. Outbound network calls to commercial AI APIs are impossible for `LOCAL_ONLY` tenders at the gateway layer.
2. **Prompt-Injection Hardening:**
   - Uploaded RFP documents are treated as **untrusted input**.
   - Prompts wrap extracted text in explicit boundary tags (`<untrusted_tender_document>...</untrusted_tender_document>`) with system instructions to ignore directives inside document text.
   - Outputs are parsed via strict Pydantic JSON schemas (`structured_output`); any malformed or uncited output is rejected or quarantined.
3. **Secret & PII Redaction:**
   - AI usage logs store token counts, timings, and model IDs—never raw sensitive payloads or API keys.

---

## 5. Secrets & Cryptography
- **Environment Secrets:** Master `JWT_SECRET_KEY`, `APP_ENCRYPTION_KEY` (32-byte Fernet/AES-256 key), DB credentials, and MinIO keys are injected strictly via environment variables / secret mounts—never committed to Git.
- **Database Envelope Encryption:** Third-party LLM API keys entered in Module 17 are encrypted before persistence using `APP_ENCRYPTION_KEY` and masked (`sk-...xxxx`) in all API responses and audit logs.
- **Transport Security:** TLS 1.2/1.3 terminated at Nginx/Traefik reverse proxy in production; HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and strict CSP headers enforced.

---

## 6. Document Upload & Export Hardening
- **Upload Validation:** Verify actual MIME type using `libmagic` (magic bytes), enforce max file size (configurable, default 100 MB), reject active macros/executables where disallowed, and sanitize filenames via UUID storage keys.
- **ZIP Extraction Safety:** Defend against Zip-Slip (canonical path traversal check) and Zip-Bombs (decompressed size cap & file-count cap).
- **Spreadsheet Formula Injection:** Escape leading `=`, `+`, `-`, `@` in user-supplied text cells when exporting `.csv`/`.xlsx` reports.

---

## 7. Immutable Audit Trail & Vulnerability Management
- **Database-Level Immutability:** PostgreSQL role/trigger prevents `UPDATE` or `DELETE` on `audit_logs` and `ai_usage_logs`.
- **Automated Security Scanning (CI):** `bandit` (SAST), `pip-audit` (Python CVEs), `npm audit` (Frontend CVEs), `gitleaks` (secret scanning), and `trivy` (Docker image scanning).
