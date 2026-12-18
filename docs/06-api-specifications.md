# 06 – REST API Specifications
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. API Conventions & Standards
- **Base Path:** `/api/v1`
- **Documentation:** Auto-generated OpenAPI 3.1 schema at `/api/v1/openapi.json` and Swagger UI (restricted in production or behind auth).
- **Authentication:** `Authorization: Bearer <access_jwt>` (short-lived 15m) + HttpOnly `refresh_token` cookie.
- **Content-Type:** `application/json` (except `multipart/form-data` for uploads and binary streams for downloads).
- **Pagination:** `?page=1&page_size=25` returning `{ "items": [...], "total": 120, "page": 1, "page_size": 25 }`.
- **Standard Error Envelope:**
```json
{
  "error": {
    "code": "HARD_GATE_BLOCKED",
    "message": "Mandatory eligibility requirement REQ-003 is marked NOT_MET.",
    "details": { "requirement_id": "uuid", "stage": "BID_ASSESSMENT" },
    "correlation_id": "req-9f8a1b2c"
  }
}
```
- **Async Background Jobs:** Long-running tasks (document OCR/parsing, AI extraction, matching, proposal generation, ZIP export) return `202 Accepted` with `{ "job_id": "celery-task-uuid", "status_url": "/api/v1/jobs/{job_id}" }`.

---

## 2. Endpoint Catalog by Module

### 2.1 Auth & IAM (Module 16)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | Authenticate credentials, issue JWT + refresh cookie | Public |
| `POST` | `/auth/refresh` | Rotate refresh token & issue new access token | Authenticated |
| `POST` | `/auth/logout` | Revoke refresh token / blacklist JTI | Authenticated |
| `GET` | `/auth/me` | Current user profile + assigned roles + UI permissions | Authenticated |
| `GET/POST` | `/users` | List / create internal users | `ADMIN` |
| `PATCH` | `/users/{user_id}` | Update user status or role assignments | `ADMIN` |

### 2.2 AI Provider & System Config (Module 17)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `GET/POST` | `/config/ai-providers` | List (masked keys) / register LLM or Embedding provider | `ADMIN` |
| `POST` | `/config/ai-providers/{id}/test` | Health-check connectivity & model listing | `ADMIN` |
| `PUT` | `/config/ai-routes/{task_type}` | Map task (`EXTRACTION`, `MATCH`, `DRAFT`) to primary/fallback model | `ADMIN` |
| `GET/PUT` | `/config/scoring-weights` | Read / update Bid/No-Bid criteria & weights (sum = 100%) | `ADMIN` (Read: `TM`, `MGMT`) |
| `GET/PUT` | `/config/commercial-settings` | Tax profiles, default margin threshold, currency FX rates | `ADMIN`, `COMMERCIAL` |

### 2.3 Audit Logs & AI Usage Monitoring (Module 18)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `GET` | `/audit-logs` | Query immutable audit events (filters: `user_id`, `tender_id`, `action`, `from`, `to`) | `ADMIN`, `MGMT_APPROVER` |
| `GET` | `/ai-usage/summary` | Token counts, latency, error rates & estimated cost by tender/provider | `ADMIN`, `MGMT_APPROVER` |
| `GET` | `/ai-usage/logs` | Paginated AI execution telemetry records | `ADMIN`, `MGMT_APPROVER` |

### 2.4 Dashboard & Reporting (Modules 1 & 15)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `GET` | `/dashboard/overview` | Role-scoped active pipeline, deadlines, pending reviews, cert expiry alerts | All Authenticated |
| `GET` | `/reports/tender-history` | Searchable archive with outcome, win/loss stats, cycle times | `ADMIN`, `TM`, `MGMT_APPROVER` |
| `GET` | `/reports/export` | Export history/analytics as `csv` or `pdf` | `ADMIN`, `TM`, `MGMT_APPROVER` |

### 2.5 Tender Management & Documents (Modules 2, 3, 4)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `GET/POST` | `/tenders` | List accessible tenders / create tender opportunity | `TM`, `ADMIN` (Read: All) |
| `GET/PATCH` | `/tenders/{tender_id}` | Get tender details / update metadata | `TM`, `ADMIN` (Read: All) |
| `POST` | `/tenders/{tender_id}/transition` | Execute validated workflow stage transition | `TM` (or `MGMT` at approval) |
| `POST` | `/tenders/{tender_id}/outcome` | Record `WON` / `LOST` / `NO_BID` + loss reasons & lessons | `TM`, `MGMT_APPROVER` |
| `POST` | `/tenders/{tender_id}/documents` | Upload tender files / corrigenda (`multipart/form-data`) | `TM`, `ADMIN` |
| `GET` | `/tenders/{tender_id}/documents` | List documents, versions & parse/OCR status | All Authenticated |
| `GET` | `/tenders/{tender_id}/documents/{doc_id}/page/{page_no}` | Stream rendered page image/PDF + extracted blocks for side-by-side viewer | All Authenticated |
| `POST` | `/tenders/{tender_id}/documents/{doc_id}/reprocess` | Re-trigger extraction/OCR | `TM`, `ADMIN` |

### 2.6 Requirements, Risks & Bid/No-Bid (Modules 5, 6, 9)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `POST` | `/tenders/{tender_id}/requirements/extract` | Trigger async AI requirement identification (`202 Accepted`) | `TM`, `TECH_REVIEWER` |
| `GET/POST` | `/tenders/{tender_id}/requirements` | List extracted reqs (with page provenance) / add manual req | Read: All; Post: `TM`, `TECH`, `DELIVERY`, `COMM` |
| `PATCH` | `/tenders/{tender_id}/requirements/{req_id}` | Edit, verify (`VERIFIED`), split, or reject requirement | `TM`, `TECH`, `DELIVERY`, `COMM` |
| `POST` | `/tenders/{tender_id}/analysis/generate` | Trigger executive brief & risk extraction (`202 Accepted`) | `TM`, `TECH_REVIEWER` |
| `GET/PATCH` | `/tenders/{tender_id}/risks` | List / verify / edit identified risks & mitigations | Read: All; Edit: `TM`, `TECH`, `DELIVERY`, `COMM` |
| `GET/PUT` | `/tenders/{tender_id}/bid-assessment` | Compute/save Bid/No-Bid scores + check hard mandatory gates | `TM` (Input: Reviewers) |
| `POST` | `/tenders/{tender_id}/bid-assessment/decide` | Submit final Go/No-Bid or Management Hard-Gate Exception | `MGMT_APPROVER` |

### 2.7 Espirit Knowledge Repository & Capability Matching (Modules 7 & 8)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `GET/POST` | `/knowledge/items` | Search/filter / create Knowledge Repo items (profile, case studies, certs, CVs) | Read: All; Write: `ADMIN`, `TM`, `DELIVERY_PM` |
| `POST` | `/knowledge/items/{id}/files` | Upload supporting doc & trigger Qdrant indexing | `ADMIN`, `TM`, `DELIVERY_PM` |
| `GET/POST` | `/knowledge/resources` | Manage team skill & availability profiles (no rates) | Read: All; Write: `ADMIN`, `DELIVERY_PM` |
| `POST` | `/knowledge/search` | Hybrid semantic + metadata search (for verification UI) | All Authenticated |
| `POST` | `/tenders/{tender_id}/capability-matches/run` | Trigger AI capability matching over verified requirements (`202 Accepted`) | `TM`, `TECH_REVIEWER` |
| `GET/PATCH` | `/tenders/{tender_id}/capability-matches/{match_id}` | View match + evidence chunks; verify/override evidence link | Read: All; Edit: `TECH`, `DELIVERY`, `TM` |

### 2.8 Compliance Matrix & Proposal Drafting (Modules 10 & 11)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `POST` | `/tenders/{tender_id}/compliance-matrix/build` | Initialize/sync Compliance Matrix from verified requirements | `TM`, `TECH_REVIEWER` |
| `GET/PATCH` | `/tenders/{tender_id}/compliance-matrix/{item_id}` | Update compliance status, evidence link, response, sign-off | `TM`, `TECH`, `DELIVERY`, `COMM` |
| `GET` | `/tenders/{tender_id}/compliance-matrix/export` | Download formatted `.xlsx` Compliance Matrix | All Authenticated |
| `POST` | `/tenders/{tender_id}/proposals` | Create proposal version from template / TOC | `TM`, `TECH_REVIEWER` |
| `POST` | `/tenders/{tender_id}/proposals/{ver_id}/sections/{sec_id}/draft` | AI-draft section strictly from verified evidence (`202 Accepted`) | `TM`, `TECH`, `DELIVERY` |
| `PATCH` | `/tenders/{tender_id}/proposals/{ver_id}/sections/{sec_id}` | Save manual edits & trigger grounding/citation check | `TM`, `TECH`, `DELIVERY` |
| `GET` | `/tenders/{tender_id}/proposals/{ver_id}/export-docx` | Export compiled branded `.docx` proposal | All Authenticated |

### 2.9 Effort Estimation & Commercial Pricing (Module 12)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `GET/POST` | `/rate-cards` | Manage confidential resource rate cards | `ADMIN`, `COMMERCIAL_REVIEWER` (Read: `MGMT`) |
| `GET/PUT` | `/tenders/{tender_id}/wbs` | View / edit WBS effort hours & role grades (rate-free payload) | `DELIVERY_PM`, `TM`, `COMMERCIAL`, `MGMT` |
| `POST` | `/tenders/{tender_id}/commercials/calculate` | Run deterministic pricing engine & save snapshot | `COMMERCIAL_REVIEWER` |
| `GET` | `/tenders/{tender_id}/commercials/snapshots` | Full rate/margin breakdown (**403 for Tech/Delivery; summary-only option for TM**) | `COMMERCIAL_REVIEWER`, `MGMT_APPROVER` (`TM`: summary only) |

### 2.10 Approvals & Submission Packages (Modules 13 & 14)
| Method | Endpoint | Purpose | Allowed Roles |
| :--- | :--- | :--- | :--- |
| `POST` | `/tenders/{tender_id}/approvals/submit` | Initiate multi-role approval cycle | `TM` |
| `POST` | `/tenders/{tender_id}/approvals/{req_id}/decide` | `APPROVE` or `REQUEST_CHANGES` for assigned role stage | Assigned Role (`TECH`, `DELIVERY`, `COMM`, `MGMT`) |
| `GET/POST` | `/tenders/{tender_id}/comments` | Anchored review comment threads | All Authenticated |
| `GET/PUT` | `/tenders/{tender_id}/submission-package/checklist` | Update submission checklist items | `TM` |
| `POST` | `/tenders/{tender_id}/submission-package/build` | Compile final `.zip` + `manifest.json` (`202 Accepted`) | `TM` |
| `POST` | `/tenders/{tender_id}/submission-package/record-manual` | Record manual submission proof & reference ID | `TM` |
| `GET` | `/jobs/{job_id}` | Poll async Celery job status, progress %, and error details | All Authenticated |
