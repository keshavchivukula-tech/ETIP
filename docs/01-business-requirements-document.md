# 01 – Business Requirements Document (BRD)
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Organization:** Espirit Technologies Pvt. Ltd.  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Executive Summary
Espirit Technologies Pvt. Ltd. responds to RFPs, tenders, RFQs, and technical/commercial solicitations across enterprise and public-sector clients. Currently, tender qualification, requirement extraction, capability verification, compliance matrix drafting, effort estimation, and multi-stakeholder review rely on manual document reading and fragmented spreadsheets/documents. This introduces slow turnaround times, inconsistent bid/no-bid discipline, risk of missing mandatory eligibility clauses, and difficulty reusing historical company evidence.

**ETIP** is an internal, evidence-grounded tender intelligence and proposal management platform designed for **5–15 initial internal users**. It combines structured workflow governance, deterministic commercial calculations, a central Espirit Knowledge Repository, and human-in-the-loop AI assistance to accelerate tender analysis and proposal preparation without compromising accuracy, compliance, or commercial confidentiality.

---

## 2. Business Objectives & Success Metrics

| ID | Business Objective | Measurable KPI / Target |
| :--- | :--- | :--- |
| **BO-01** | Reduce time from tender upload to Bid/No-Bid readiness | >= 60% reduction in initial requirement extraction & qualification turnaround |
| **BO-02** | Eliminate missed mandatory eligibility or compliance clauses | 100% of extracted requirements linked to source document + page number & compliance status |
| **BO-03** | Prevent unverified/hallucinated claims in proposals | 0 uncited capability claims permitted in approved proposals; explicit `MISSING_EVIDENCE` flagging |
| **BO-04** | Enforce deterministic commercial accuracy & confidentiality | 0 AI-computed pricing figures; 100% rate-card isolation from unauthorized roles |
| **BO-05** | Build institutional bid memory and win/loss intelligence | 100% of submitted/no-bid tenders archived with outcome, effort, and reusable lessons learned |

---

## 3. Scope

### 3.1 In Scope (v1.0)
- Manual upload and version management of tender documents (PDF, DOCX, XLSX, scanned PDF, ZIP bundles).
- Asynchronous text/table extraction and OCR with page-level provenance.
- AI-assisted requirement identification, risk analysis, capability matching, compliance matrix drafting, and technical proposal section drafting—all gated by mandatory human review.
- Central Espirit Knowledge Repository (structured records + RAG-indexed documents).
- Configurable Bid/No-Bid scoring with hard mandatory eligibility gates.
- WBS effort estimation and deterministic commercial pricing engine.
- Multi-role sequential/parallel review, approval, and submission package export (DOCX/XLSX/PDF/ZIP).
- Tender history, reporting, RBAC user management, AI provider configuration, and immutable audit/AI usage logs.

### 3.2 Out of Scope (v1.0)
- Automated scraping of external procurement portals or automated electronic tender submission.
- Conversational free-form chatbot UI disconnected from structured tender workflows.
- Multi-tenant SaaS onboarding for external companies.
- Native ERP/HRMS payroll sync (handled via configurable Resource Profiles and Rate Cards inside ETIP).

---

## 4. Stakeholder & User Personas (5–15 Internal Users)

| Role | Primary Responsibilities | Key Boundaries / Restrictions |
| :--- | :--- | :--- |
| **Administrator** | User/role provisioning, AI provider setup, scoring weight & system config, audit & AI cost monitoring | Cannot unilaterally bypass multi-role proposal approvals unless explicitly assigned another role |
| **Tender Manager** | Creates opportunities, uploads documents/addenda, drives workflow stages, compiles submission packages, tracks outcomes | Cannot view internal unit cost rates or gross margin breakdowns (sees summary bid totals only) |
| **Technical Reviewer** | Verifies extracted technical requirements, reviews technical risks, validates capability matches, drafts/approves technical proposal & compliance responses | No access to commercial pricing or resource rate cards |
| **Delivery / Project Manager** | Reviews delivery timelines/SLA risks, maintains team skills/case studies, enters WBS effort hours & skill levels | Cannot view internal cost/bill unit rates or final commercial margins |
| **Commercial Reviewer** | Reviews commercial/legal terms, applies rate cards, taxes, discounts, and margins, generates pricing sheets, gives commercial sign-off | Cannot alter technical compliance claims without Technical Reviewer sign-off |
| **Management Approver** | Reviews Bid/No-Bid recommendations (including hard-gate exception requests), reviews full technical+commercial summary, grants final Go/No-Go and Proposal Approval | Read-only on system configuration; full read on audit and commercial margins |

---

## 5. High-Level Business Process & Governance Rules

### 5.1 End-to-End Business Process
1. **Opportunity Intake:** Tender Manager registers an RFP/RFQ with client, deadline, currency, and data-confidentiality (`ai_policy`) classification.
2. **Document Ingestion:** Tender documents and corrigenda are manually uploaded and processed into page-indexed blocks and tables.
3. **Requirement & Risk Verification:** AI proposes categorized requirements and risks with exact document + page citations; reviewers verify, edit, split, or add missed items.
4. **Capability Matching:** System matches verified requirements against the Espirit Knowledge Repository, flagging `MATCHED`, `PARTIAL`, or `MISSING_EVIDENCE` (never fabricating evidence).
5. **Bid/No-Bid Gate:** Tender Manager scores configurable weighted criteria and evaluates mandatory eligibility gates. Failed mandatory criteria block progression unless a Management Approver logs a formal exception.
6. **Compliance & Technical Drafting:** Reviewers finalize the Compliance Matrix and assemble grounded technical proposal sections using Espirit templates and cited evidence.
7. **Effort & Commercial Pricing:** Delivery PM estimates effort hours by role/grade; Commercial Reviewer applies restricted rate cards, overheads, taxes, and contingencies via deterministic calculation rules.
8. **Multi-Stage Approval:** Technical, Delivery, Commercial, and Management Approvers sign off. Approved artifacts are version-frozen.
9. **Submission Package & Outcome:** Tender Manager verifies the submission checklist, exports the final package, submits manually outside ETIP, and records submission proof and eventual Won/Lost outcome.

### 5.2 Non-Negotiable Business Rules
- **BR-01 (Manual Upload & Submission):** Tenders are uploaded manually; ETIP never auto-submits to client portals.
- **BR-02 (Human-in-the-Loop):** AI-generated outputs remain `DRAFT` / `AI_SUGGESTED` until explicitly approved by an authorized user.
- **BR-03 (Source Provenance):** Every extracted requirement retains source `document_id` and `page_number` (wherever available in the source format).
- **BR-04 (Strict Grounding):** Capability matches and proposal claims must cite an existing Knowledge Repository item or document chunk. Missing evidence must be surfaced as `MISSING_EVIDENCE` or `CLARIFICATION_REQUIRED`.
- **BR-05 (No Hallucinated Entities):** Never invent certifications, project references, clients, capabilities, or staff availability.
- **BR-06 (Hard Eligibility Gates):** Mandatory eligibility conditions act as hard Bid/No-Bid blockers; any exception requires Management Approver sign-off with recorded justification.
- **BR-07 (Configurable Governance):** Bid scoring weights, tax rules, margin thresholds, and AI provider credentials are externally configurable—never hardcoded.
- **BR-08 (Deterministic Financials):** All effort totals, unit extensions, taxes, discounts, and margins are computed by deterministic Python logic.
- **BR-09 (Commercial Confidentiality):** Resource unit rates, cost bases, and margins are restricted to Commercial Reviewer, Management Approver, and Administrator (config).
- **BR-10 (Comprehensive Auditability):** All logins, CRUD on sensitive records, approvals, rejections, exports, and AI calls are logged immutably.

---

## 6. Default Configurable Policies (Pending Client Override)
- **Currencies & Taxes:** Multi-currency support configurable per tender (default base: `INR` and `USD`; configurable tax profiles such as GST).
- **Pricing Models:** Support Time & Materials (T&M), Fixed Price (with contingency %), Milestone-based, and BoQ Unit-Rate schedules.
- **Confidentiality Routing:** Each tender carries an `ai_policy` (`COMMERCIAL_ALLOWED` vs. `LOCAL_ONLY` via Ollama) to enforce client NDA/residency requirements.
- **Authentication:** Local JWT + Argon2id with an `AuthProvider` abstraction ready for future OIDC/Entra/Google Workspace SSO.
