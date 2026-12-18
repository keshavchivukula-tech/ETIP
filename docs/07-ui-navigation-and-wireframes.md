# 07 – UI Navigation & Wireframes
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. UX Design Philosophy (Anti-Chatbot, Evidence-First)
ETIP is a **structured enterprise workspace**, not a conversational chat interface. Every screen emphasizes:
- **Stage Awareness:** Persistent tender lifecycle stepper showing current gate and blockers.
- **Side-by-Side Provenance:** Extracted requirements, risks, and capability claims always sit alongside the source PDF page or Knowledge Repository evidence card.
- **Visual Verification Badges:** Clear badges distinguish `AI_SUGGESTED` (amber), `VERIFIED` (green), `MISSING_EVIDENCE` (red), and `NEEDS_REVALIDATION` (purple).
- **Role-Aware UI:** Navigation items and commercial tabs dynamically hide or mask restricted rate/margin data based on the signed-in user's RBAC claims.

---

## 2. Global Navigation Hierarchy

```text
ETIP Top Bar: [Espirit Logo]  [Global Tender Search]  [Cert Expiry Alerts (2)]  [Role Badge | User Menu]
│
├── 1. Dashboard (/)
├── 2. Tenders (/tenders)
│   └── Tender Workspace (/tenders/:id)
│       ├── Overview & Timeline
│       ├── Documents & Parsing
│       ├── Requirements & Risks (Split PDF Viewer)
│       ├── Capability Match & Gaps
│       ├── Bid / No-Bid Gate
│       ├── Compliance Matrix
│       ├── Technical Proposal
│       ├── Effort & Commercials   <-- WBS only for Delivery PM; Full Pricing for Commercial/Mgmt
│       ├── Review & Approvals
│       └── Submission Package
├── 3. Knowledge Repository (/knowledge)
│   ├── Company Profile & Services
│   ├── Case Studies & Past Proposals
│   ├── Team Skills & Availability
│   ├── Policies & Certifications
│   └── Rate Cards (Restricted: Admin, Commercial, Mgmt)
├── 4. History & Reports (/reports)
└── 5. Administration (/admin)    <-- Restricted: Admin (+ Audit read for Mgmt)
    ├── Users & Roles
    ├── AI Providers & Task Routing
    ├── Scoring Weights & Tax/Margin Config
    └── Audit Logs & AI Usage Monitor
```

---

## 3. Key Screen Wireframes

### 3.1 Tender Workspace – Requirement Verification (Split-Pane Evidence View)
```text
+---------------------------------------------------------------------------------------------------+
| <- Tenders | RFP-2026-014: National Health Portal Modernization | Stage: [3. Analysis Review]       |
| Stepper: (1)Intake -> (2)Docs -> [*3.Reqs/Risks*] -> (4)Match -> (5)BidGate -> (6)Draft -> (7)Appr|
+---------------------------------------------------------------------------------------------------+
| [Documents] [Reqs & Risks] [Capability Match] [Bid/No-Bid] [Compliance] [Proposal] [Commercials]  |
+-------------------------------------------------+-------------------------------------------------+
| EXTRACTED REQUIREMENTS (42 Total | 12 Pending)  | SOURCE DOCUMENT VIEWER                          |
| Filter: [All v] [Mandatory Only] [AI_SUGGESTED] | File: [Main_RFP_v1.pdf v]   Page: [< 14 / 86 >] |
| +---------------------------------------------+ | +---------------------------------------------+ |
| | REQ-014  [MANDATORY]  [AI_SUGGESTED]        | | |  Section 4.2 Mandatory Eligibility          | |
| | Ref: Main_RFP_v1.pdf | p. 14 | Sec 4.2      | | |                                             | |
| | "Bidder must hold valid ISO 27001:2022      | | |  4.2.1 Security Certification               | |
| |  certification at time of bid submission."  | | |  [HIGHLIGHTED]: "The Bidder must hold valid | |
| | [Verify] [Edit] [Split] [Reject]            | | |  ISO 27001:2022 certification at the time   | |
| +---------------------------------------------+ | |  of bid submission and attach copy..."      | |
| | REQ-015  [TECHNICAL]  [VERIFIED by TechRev] | | |                                             | |
| | Ref: Main_RFP_v1.pdf | p. 14 | Sec 4.3      | | |                                             | |
| | "System must support OIDC SSO & RBAC."      | | |                                             | |
| +---------------------------------------------+ | +---------------------------------------------+ |
+-------------------------------------------------+-------------------------------------------------+
```

### 3.2 Capability Matching & Gap Inspector (Module 8)
```text
+---------------------------------------------------------------------------------------------------+
| Capability Matching Summary: [18 Full]  [7 Partial]  [3 MISSING_EVIDENCE]  [Run Re-Match]         |
+-------------------------------------------------+-------------------------------------------------+
| REQUIREMENT                                     | MATCHED ESPIRIT EVIDENCE (Verified Only)        |
| REQ-014: Valid ISO 27001:2022 Certification     | Status: [FULL MATCH - VERIFIED]                 |
|                                                 | Source: Policy/Cert #CERT-004 (Valid->2027-11)  |
|                                                 | Snippet: "ISO/IEC 27001:2022 Cert #IN-8821..."  |
+-------------------------------------------------+-------------------------------------------------+
| REQ-029: 24x7 Hindi & Tamil Helpdesk SLA        | Status: [MISSING_EVIDENCE - BLOCKER]            |
|                                                 | System Note: No Knowledge Repo record found     |
|                                                 | confirming Tamil language helpdesk coverage.    |
|                                                 | Action: [Link Manual Evidence] [Flag Clarify]   |
+-------------------------------------------------+-------------------------------------------------+
```

### 3.3 Bid / No-Bid Assessment Gate (Module 9)
```text
+---------------------------------------------------------------------------------------------------+
| HARD ELIGIBILITY GATES (All must pass to unlock Proposal Drafting)                                |
| [PASS] REQ-001 Turnover >= 25 Cr INR       [FAIL] REQ-029 24x7 Tamil Support Center               |
| -> Gate Status: BLOCKED (1 Mandatory Gate Failed)                                                 |
+---------------------------------------------------------------------------------------------------+
| WEIGHTED QUALIFICATION SCORECARD (Configured Weights = 100%)                                      |
| Criterion                  Weight   Score (0-10)   Weighted   Notes                               |
| Technical Fit               30%       8.5           25.5      Strong microservices & FHIR match   |
| Domain Case Studies         25%       7.0           17.5      2 healthcare deliveries in 2024-25    |
| Delivery Readiness          20%       6.0           12.0      Need 2 senior QA allocations          |
| Commercial Attractiveness   15%       8.0           12.0      Estimated margin ~24%                 |
| Risk Profile                10%       7.0            7.0      Standard SLA penalties                |
| TOTAL WEIGHTED SCORE: 74.0 / 100                                                                  |
+---------------------------------------------------------------------------------------------------+
| Decision Actions (Management Approver):                                                           |
| [Approve NO-BID]   [Request Exception & Proceed (Requires Written Justification)]                 |
+---------------------------------------------------------------------------------------------------+
```

### 3.4 Effort & Commercial Pricing Split View (Module 12)
- **Delivery PM View:** Displays WBS Phase, Task, Role Grade, Location Tier, Estimated Hours, and Assumptions ONLY. Unit rates, cost, discount, and margin columns are omitted from both DOM and API responses.
- **Commercial Reviewer / Management Approver View:** Displays WBS hours joined with selectable Rate Card, Cost Rate, Bill Rate, Overhead %, Contingency %, Discount %, Tax %, Net Bid Value, and Gross Margin % (with red warning banner if below `min_margin_pct`).

---

## 4. Responsive Design & Accessibility Standards
- Desktop-first workspace (1280px+) optimized for split-pane PDF + table workflows, with responsive tablet/mobile drawer navigation for Management Approvers reviewing dashboards or signing off approvals on the go.
- Keyboard shortcuts (`J`/`K` next requirement, `V` verify) and WCAG 2.1 AA contrast compliance.
