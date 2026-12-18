# 10 – Deployment Architecture
**Project:** ETIP – Espirit Tender Intelligence Platform  
**Version:** 1.0 (Phase 1 Specification)  
**Status:** Pending Approval

---

## 1. Deployment Philosophy
ETIP is packaged as **Docker containers** designed to run identically across:
1. **Local Developer Workstations** (`docker compose up`)
2. **Espirit On-Premise / Private Server** (single-host Docker Compose with TLS reverse proxy + optional GPU for Ollama)
3. **Private Cloud / Kubernetes** (AWS/Azure/GCP VPC using managed PostgreSQL, S3, and Redis, or containerized equivalents)

---

## 2. Production / Private-Cloud Container Topology

```mermaid
flowchart TB
    Users["Espirit Internal Users (5-15, VPN / Corporate LAN)"]
    Proxy["Nginx / Traefik Reverse Proxy (TLS 1.3, Rate Limit, Security Headers)"]

    subgraph AppTier["Application Containers"]
        FE["etip-frontend (Nginx + Static React/TS Build)"]
        API["etip-api (FastAPI + Gunicorn/Uvicorn Workers)"]
        WorkerIngest["etip-worker-ingest (Celery: Docling/OCR/Parsing)"]
        WorkerAI["etip-worker-ai (Celery: Extract/Match/Draft/Export)"]
        Beat["etip-scheduler (Celery Beat: Alerts & Cleanup)"]
    end

    subgraph DataTier["Persistence & AI Tier"]
        PG[("PostgreSQL 16 (Persistent Volume / Managed RDS)")]
        QD[("Qdrant (Persistent Volume)")]
        RD[("Redis 7 (AOF Enabled)")]
        MINIO[("MinIO / S3 Object Storage")]
        OLLAMA["Ollama Container (Optional Local LLM + Embeddings)"]
    end

    Users --> Proxy
    Proxy --> FE
    Proxy -- "/api/*" --> API
    API --> PG & RD & MINIO & QD
    RD --> WorkerIngest & WorkerAI & Beat
    WorkerIngest & WorkerAI --> PG & RD & MINIO & QD & OLLAMA
```

---

## 3. Recommended Host & Resource Sizing

| Component | Baseline (Cloud LLM + Local OCR/Embed) | Full Local AI (with Ollama 14B–32B) |
| :--- | :--- | :--- |
| **CPU** | 8 vCPU | 16 vCPU |
| **RAM** | 16–32 GB | 48–64 GB |
| **GPU** | Optional (CPU RapidOCR/Docling works) | NVIDIA GPU >= 24 GB VRAM (e.g., L4 / A10G / RTX 4090) |
| **Storage** | 200 GB SSD (OS + PG + Qdrant + MinIO) | 500 GB NVMe SSD (models + docs + backups) |

*Note: `etip-worker-ingest` is isolated from `etip-worker-ai` so heavy OCR jobs on a 300-page scanned PDF do not starve lightweight API or AI orchestration tasks.*

---

## 4. Environment Configuration & Secrets Contract
All runtime configuration is supplied via `.env` / secret mounts (with `.env.example` committed, never `.env`):
- **Core:** `ENV`, `LOG_LEVEL`, `CORS_ORIGINS`, `JWT_SECRET_KEY`, `APP_ENCRYPTION_KEY`
- **Database & Broker:** `DATABASE_URL`, `REDIS_URL`, `QDRANT_URL`, `QDRANT_API_KEY`
- **Object Storage:** `S3_ENDPOINT_URL`, `S3_BUCKET_NAME`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`
- **Default AI Bootstrap (optional):** `OLLAMA_BASE_URL`, `DEFAULT_EMBEDDING_MODEL`, `MAX_UPLOAD_MB=100`

---

## 5. Rollout, Backup & Disaster Recovery

### 5.1 Zero-Mistake Migration & Deployment Flow
1. Pull tagged container images (`ghcr.io/espirit/etip-api:<semver>`, `etip-frontend:<semver>`).
2. Run pre-deploy database backup snapshot.
3. Run `alembic upgrade head` via one-shot migration container; abort rollout if migration fails.
4. Roll `api`, `workers`, `beat`, and `frontend` containers; verify `/api/v1/health/ready` checks PG, Redis, Qdrant, and MinIO connectivity.

### 5.2 Backup & Recovery Strategy (RPO <= 24h, RTO <= 4h)
- **PostgreSQL:** Nightly `pg_dump` (custom format, encrypted) + continuous WAL archiving if required.
- **Qdrant:** Nightly Qdrant Collection Snapshots API export to backup bucket (also fully rebuildable from PostgreSQL `document_blocks` + MinIO `knowledge_files` if ever needed).
- **MinIO / S3:** Bucket versioning enabled + nightly encrypted sync to off-host backup storage.
- **Restore Drill:** Quarterly automated restore test verifying DB + MinIO + Qdrant consistency.

---

## 6. Observability & Operations
- **Structured Logging:** JSON logs (`timestamp`, `level`, `service`, `correlation_id`, `user_id`, `tender_id`, `message`) shipped to stdout for Docker log driver / Loki / CloudWatch.
- **Health Checks:**
  - `GET /api/v1/health/live` (process alive)
  - `GET /api/v1/health/ready` (verifies PostgreSQL, Redis, Qdrant, MinIO reachability)
- **Metrics:** `/metrics` Prometheus endpoint exposing HTTP latencies, Celery queue depth, OCR duration, and AI provider error/token counters.
