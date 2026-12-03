# DocuFlow — System Architecture

> **Version:** 1.0  
> **Last updated:** 2026-11-29  
> **Based on:** PRD Section 6, codebase inspection (`app/`)

---

## 1. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENT (Browser)                               │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │   Login     │  │  Dashboard  │  │  Documents  │  │  Reports    │  ...   │
│  │   Page      │  │   (KPIs)    │  │  Upload     │  │  Export     │        │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘        │
└─────────┼────────────────┼────────────────┼────────────────┼────────────────┘
          │                │                │                │
          ▼                ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          FASTAPI APPLICATION (app/)                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        SECURITY MIDDLEWARE                          │   │
│  │  • Security Headers (CSP, HSTS, X-Frame, XSS, Referrer)            │   │
│  │  • CORS (configurable)                                              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         API ROUTERS (app/api/)                      │   │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐  │   │
│  │  │ auth   │ │ users  │ │ docs   │ │ proc   │ │ reviews│ │reports │  │   │
│  │  │schedules│ │analytics│ │ views  │                                        │   │
│  │  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘ └────────┘  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    DEPENDENCY INJECTION (app/api/deps.py)           │   │
│  │  • get_db()          → SQLAlchemy Session                           │   │
│  │  • get_current_user()→ JWT validation + User model                  │   │
│  │  • require_role()    → RBAC enforcement (Admin/Manager/Viewer)      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        SERVICE LAYER (app/services/)                │   │
│  │  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────────┐   │   │
│  │  │ document_service│ │ processing_svc  │ │   review_service    │   │   │
│  │  │ - upload        │ │ - start_job     │ │ - get_review_queue  │   │   │
│  │  │ - list/get      │ │ - route_by_type │ │ - update_field      │   │   │
│  │  │ - download      │ │ - handle_error  │ │ - approve_record    │   │   │
│  │  └─────────────────┘ └─────────────────┘ └─────────────────────┘   │   │
│  │  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────────┐   │   │
│  │  │  auth_service   │ │ analytics_svc   │ │   report_service    │   │   │
│  │  │ - hash/verify   │ │ - kpi_calc      │ │ - generate_excel    │   │   │
│  │  │ - create_token  │ │ - format_stats  │ │ - generate_pdf      │   │   │
│  │  │ - decode_token  │ │ - export_data   │ │ - list_reports      │   │   │
│  │  └─────────────────┘ └─────────────────┘ └─────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    PROCESSING PIPELINES (app/processors/)           │   │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │   │
│  │  │pdf_processor│ │img_processor│ │excel_processor│ │csv_processor│   │   │
│  │  │- PyMuPDF    │ │- Pillow+    │ │- OpenPyXL   │ │- Pandas     │   │   │
│  │  │- text extract│ │  Tesseract  │ │- sheet parse│ │- df parse   │   │   │
│  │  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    EXTRACTION & VALIDATION (app/extractors/,        │   │
│  │                                                                       │   │
│  │  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────────┐   │   │
│  │  │ pattern_extractor│ │  normalizers    │ │   validators/       │   │   │
│  │  │ - regex patterns │ │ - date/num/    │ │ - engine.py         │   │   │
│  │  │ - invoice/name/  │ │   currency fmt │ │ - base.py (rules)   │   │   │
│  │  │   date/amount    │ │ - cleanup      │ │ - Required, Format, │   │   │
│  │  │ - confidence     │ └─────────────────┘ │   Duplicate,        │   │   │
│  │  │   scoring        │                     │   Consistency       │   │   │
│  │  └─────────────────┘                     └─────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    REPORT GENERATORS (app/report_generators/)       │   │
│  │  ┌─────────────────┐ ┌─────────────────┐                           │   │
│  │  │ excel_generator │ │  pdf_generator  │                           │   │
│  │  │ - OpenPyXL      │ │ - ReportLab     │                           │   │
│  │  │ - styled sheets │ │ - landscape     │                           │   │
│  │  │ - KPI summaries │ │ - tables        │                           │   │
│  │  │ - cond. format  │ │ - charts        │                           │   │
│  │  └─────────────────┘ └─────────────────┘                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    BACKGROUND TASKS (app/tasks/)                    │   │
│  │  ┌─────────────────┐ ┌─────────────────┐                           │   │
│  │  │ processing_tasks│ │   celery_app    │                           │   │
│  │  │ - process_doc   │ │ - broker/redis  │                           │   │
│  │  │ - generate_rpt  │ │ - beat schedule │                           │   │
│  │  │ - retry_logic   │ │ - result backend│                           │   │
│  │  └─────────────────┘ └─────────────────┘                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
          │                                    │
          ▼                                    ▼
┌─────────────────────┐              ┌─────────────────────┐
│   POSTGRESQL /      │              │      REDIS          │
│   SQLITE (DB)       │              │  (Broker + Results) │
│  ┌───────────────┐  │              │  ┌───────────────┐  │
│  │ Users         │  │              │  │ Celery Queue  │  │
│  │ Documents     │  │              │  │ Task Results  │  │
│  │ ProcessingJobs│  │              │  │ Beat Schedule │  │
│  │ ExtractedRecs │  │              │  └───────────────┘  │
│  │ ExtractedFields│ │              └─────────────────────┘
│  │ ValidationRes │  │
│  │ ProcessingLogs│  │
│  │ Reports       │  │
│  │ Schedules     │  │
│  │ AuditLogs     │  │
│  └───────────────┘  │
└─────────────────────┘
```

---

## 2. Component Descriptions

### 2.1 API Layer (`app/api/`)

| Router | Endpoints | Responsibility |
|--------|-----------|----------------|
| `auth.py` | `POST /login`, `POST /logout`, `GET /me` | JWT login, session, current user |
| `users.py` | `GET/POST/PUT/DELETE /users` | Admin-only user management |
| `documents.py` | `POST /upload`, `GET /`, `GET /{id}`, `GET /{id}/download` | File upload, list, metadata, download |
| `processing.py` | `POST /start`, `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/retry` | Job lifecycle, retry |
| `reviews.py` | `GET /queue`, `GET /records/{id}`, `PUT /records/{id}`, `POST /records/{id}/approve` | Human-in-the-loop review |
| `reports.py` | `POST /generate`, `GET /`, `GET /{id}/download` | Report generation & download |
| `schedules.py` | CRUD `/schedules`, `POST /schedules/{id}/toggle` | Scheduled job management |
| `analytics.py` | `GET /kpis`, `GET /throughput`, `GET /confidence` | Dashboard KPIs, metrics |
| `views.py` | `GET /`, `GET /login`, `GET /dashboard`, ... | Jinja2 template rendering |

### 2.2 Security & Auth (`app/api/deps.py`, `app/services/auth_service.py`)

| Component | Purpose |
|-----------|---------|
| `get_db()` | FastAPI dependency → SQLAlchemy `Session` (request-scoped) |
| `get_current_user()` | Validates JWT from `Authorization: Bearer` header or cookie; returns `User` model |
| `require_role(roles)` | Dependency factory → enforces RBAC (Admin / Processing Manager / Viewer) |
| `hash_password()` | bcrypt with salt (cost factor 12) |
| `verify_password()` | bcrypt check |
| `create_access_token()` | JWT HS256, `sub=user.id`, `exp=now+ACCESS_TOKEN_EXPIRE_MINUTES` |
| `decode_token()` | Validates signature, expiration, returns payload |

**Token flow:**
1. User submits credentials → `POST /api/auth/login`
2. Server verifies bcrypt hash → creates JWT
3. Returns `access_token` in JSON + sets `HttpOnly; Secure; SameSite=lax` cookie
4. Subsequent requests: `Authorization: Bearer <token>` **or** cookie automatically sent
5. `get_current_user()` decodes → loads User from DB → attaches to request

### 2.3 Data Models (`app/models/`)

| Model | Key Fields | Relationships |
|-------|------------|---------------|
| `User` | id, name, email, password_hash, role, is_active, last_login | 1→N Documents, Jobs, Reports, AuditLogs |
| `Document` | id, uploaded_by, original_filename, stored_filename, file_type, file_size, checksum, storage_reference, upload_status | N→1 User; 1→N ProcessingJobs |
| `ProcessingJob` | id, document_id, created_by, processing_type, extraction_config, status, started_at, completed_at, error_summary | N→1 Document, User; 1→N ExtractedRecords, Logs, Reports, ScheduledJobExecutions |
| `ExtractedRecord` | id, processing_job_id, record_number, extracted_data (JSONB), validation_status, confidence_score, is_approved | N→1 Job; 1→N ExtractedFields, ValidationResults |
| `ExtractedField` | id, extracted_record_id, field_name, extracted_value, normalized_value, confidence_score, extraction_source, validation_status | N→1 Record |
| `ValidationResult` | id, extracted_record_id, field_name, validation_rule, status, message | N→1 Record |
| `ProcessingLog` | id, processing_job_id, log_level, event_type, message | N→1 Job |
| `GeneratedReport` | id, processing_job_id, report_type, filename, storage_reference, generated_by | N→1 Job, User |
| `ScheduledJob` | id, name, created_by, schedule_type, schedule_config, is_active, next_run_at | N→1 User; 1→N ScheduledJobExecutions |
| `AuditLog` | id, user_id, action, entity_type, entity_id, old_values, new_values | N→1 User |

### 2.4 Processing Pipelines (`app/processors/`)

| Processor | Input Types | Libraries | Output |
|-----------|-------------|-----------|--------|
| `pdf_processor.py` | Digital PDF (text-based) | PyMuPDF (fitz) | Raw text blocks, page count |
| `image_processor.py` | PNG, JPG, TIFF, scanned PDF | Pillow (preprocess) + pytesseract (OCR) | OCR text, confidence per word |
| `excel_processor.py` | .xlsx, .xls | OpenPyXL | Sheet data as list of dicts |
| `csv_processor.py` | .csv | Pandas | DataFrame → list of dicts |

**Routing logic** (`processing_service.py`):
```python
if file_type == "pdf" and is_digital_pdf:
    processor = PDFProcessor()
elif file_type in ["pdf", "png", "jpg", "tiff"]:
    processor = ImageProcessor()  # OCR path
elif file_type == "xlsx":
    processor = ExcelProcessor()
elif file_type == "csv":
    processor = CSVProcessor()
```

### 2.5 Extraction & Validation (`app/extractors/`, `app/validators/`)

**Extraction:**
- `pattern_extractor.py` — Regex patterns for: Invoice #, Date, Amount, Tax, Reference, Name, Email, Phone
- `confidence.py` — Mathematical confidence: pattern match strength + context + normalization success
- `normalizers.py` — Date parsing (multiple formats), currency normalization, phone/email cleanup

**Validation Rules** (`validators/base.py`, `validators/engine.py`):
| Rule | Description |
|------|-------------|
| `Required` | Field must be present |
| `Format` | Email, date (YYYY-MM-DD), phone, currency regex |
| `Duplicate` | Same value across records (configurable) |
| `Consistency` | Due date ≥ Invoice date; Total ≥ Subtotal; Tax calculation |
| `Range` | Numeric bounds (e.g., amount > 0) |

**Status values:** `VALID`, `WARNING`, `INVALID`, `NEEDS_REVIEW`

### 2.6 Report Generation (`app/report_generators/`)

| Generator | Library | Features |
|-----------|---------|----------|
| `excel_generator.py` | OpenPyXL | Multi-sheet workbook: Summary, Records, Fields, Validation, KPIs; conditional formatting (red/yellow/green), charts |
| `pdf_generator.py` | ReportLab | Landscape PDF: Cover page, KPI tables, record details, validation summary, page numbers |

### 2.7 Background Processing (`app/tasks/`)

| Task | Trigger | Retry Policy |
|------|---------|--------------|
| `process_document_task` | `POST /processing/start` or scheduled job | 3 retries, exponential backoff (2^retry min) |
| `generate_report_task` | `POST /reports/generate` | 2 retries |
| `scheduled_job_executor` | Celery Beat (cron/interval) | No retry (logs failure) |

**Celery config** (`app/tasks/celery_app.py`):
- Broker: Redis (from `CELERY_BROKER_URL`)
- Result backend: Redis (from `CELERY_RESULT_BACKEND`)
- Serialization: JSON
- Timezone: UTC
- Beat scheduler: `celery_beat` service

---

## 3. Data Flow: Document Processing Lifecycle

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   UPLOAD     │────▶│   QUEUED     │────▶│  PROCESSING  │────▶│ EXTRACTION   │
│  (API)       │     │  (Job)       │     │  (Celery)    │     │  (Pipeline)  │
└──────────────┘     └──────────────┘     └──────────────┘     └──────┬───────┘
                                                                        │
                                                                        ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  REPORTS     │◀────│  APPROVED    │◀────│   REVIEW     │◀────│  VALIDATION  │
│  (Export)    │     │  (Records)   │     │  (Human)     │     │  (Engine)    │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
```

**Detailed steps:**

1. **Upload** (`POST /api/documents/upload`)
   - Validate: MIME type, extension, size (≤20MB), magic bytes
   - Compute SHA-256 checksum → deduplication check
   - Save to `storage/uploads/{uuid}{ext}`
   - Create `Document` record (status: `UPLOADED`)

2. **Start Processing** (`POST /api/processing/start`)
   - Create `ProcessingJob` (status: `QUEUED`)
   - Enqueue `process_document_task` → Celery

3. **Processing** (Celery worker)
   - Job status: `PROCESSING`
   - Route to processor by file type
   - Extract raw text / tabular data
   - Run pattern extractors → `ExtractedField` rows
   - Compute confidence scores
   - Run validation engine → `ValidationResult` rows
   - Create `ExtractedRecord` (status: `NEEDS_REVIEW` or `COMPLETED` if auto-approve)
   - Job status: `COMPLETED` or `FAILED`

4. **Review** (Human-in-the-loop)
   - `GET /api/reviews/queue` → records with `NEEDS_REVIEW`
   - Reviewer edits fields via `PUT /api/reviews/records/{id}`
   - Live re-validation on each change
   - `POST /api/reviews/records/{id}/approve` → `is_approved=true`, status `COMPLETED`

5. **Reports** (`POST /api/reports/generate`)
   - Filter approved records for job
   - Generate Excel + PDF via report generators
   - Save to `storage/reports/{uuid}.{xlsx|pdf}`
   - Create `GeneratedReport` record

6. **Download** (`GET /api/reports/{id}/download`)
   - RBAC check (Admin/Manager/Viewer with access)
   - Stream file with `Content-Disposition: attachment`

---

## 4. Security Architecture

### 4.1 Authentication
- **Password hashing:** bcrypt (cost=12) via `passlib`
- **Tokens:** JWT HS256, 24h default expiry
- **Transport:** `HttpOnly; Secure; SameSite=lax` cookie + `Authorization: Bearer` header support
- **No refresh tokens** (current limitation)

### 4.2 Authorization (RBAC)

| Endpoint Pattern | Admin | Processing Manager | Viewer |
|------------------|-------|-------------------|--------|
| `/api/auth/*` | ✓ | ✓ | ✓ |
| `/api/users/*` | ✓ | ✗ | ✗ |
| `/api/documents/upload` | ✓ | ✓ | ✗ |
| `/api/documents/*` | ✓ | ✓ (own) | ✓ (read) |
| `/api/processing/*` | ✓ | ✓ | ✓ (read) |
| `/api/reviews/*` | ✓ | ✓ | ✗ |
| `/api/reports/*` | ✓ | ✓ | ✓ (download own) |
| `/api/schedules/*` | ✓ | ✓ (limited) | ✗ |
| `/api/analytics/*` | ✓ | ✓ | ✓ |
| `/api/admin/*` | ✓ | ✗ | ✗ |

**Enforcement:** `require_role()` dependency on each route

### 4.3 File Upload Security
1. **MIME validation:** `python-magic` / `filetype` library checks actual content
2. **Extension allowlist:** `.pdf`, `.png`, `.jpg`, `.jpeg`, `.tiff`, `.csv`, `.xlsx`
3. **Size limit:** `MAX_UPLOAD_SIZE_MB` (default 20MB) at FastAPI + nginx
4. **Randomized storage names:** `uuid4() + original_ext` — no path traversal
5. **Path sanitization:** `Path(storage_dir).resolve()` boundary check before read/write

### 4.4 Input Validation
- **Pydantic v2 schemas** on all API inputs (`app/schemas/`)
- **SQLAlchemy ORM** — parameterized queries, no raw SQL
- **No `eval`/`exec`** in codebase

### 4.5 Logging & Audit
- **Structured logging:** JSON format, levels: DEBUG/INFO/WARNING/ERROR
- **AuditLog table:** Every sensitive action (login, upload, approve, delete, user mgmt)
- **ProcessingLog table:** Per-job events (start, extract, validate, error, retry)
- **No secrets in logs:** `SECRET_KEY`, passwords, tokens redacted

### 4.6 Security Headers (Middleware in `main.py`)
```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none';
```

---

## 5. Deployment Architecture

### 5.1 Development (Current)
```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Browser    │────▶│  Uvicorn    │────▶│  SQLite     │
│  (localhost)│     │  :8000      │     │  (file)     │
└─────────────┘     └──────┬──────┘     └─────────────┘
                           │
                    ┌──────┴──────┐
                    │   Redis     │
                    │  :6379      │
                    └─────────────┘
```

### 5.2 Production (Docker Compose)
```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Nginx     │────▶│   Web (xN)  │────▶│  PostgreSQL │
│  :80/:443   │     │  Uvicorn    │     │  :5432      │
│  (SSL,      │     │  Workers    │     │  (Primary)  │
│   Rate Lim) │     └──────┬──────┘     └─────────────┘
└─────────────┘            │
                    ┌──────┴──────┐     ┌─────────────┐
                    │   Redis     │     │  Celery     │
                    │  :6379      │◀───▶│  Worker (xN)│
                    │  (Cluster)  │     │  Beat (x1)  │
                    └─────────────┘     └─────────────┘
```

**Services:**
- `web` — Uvicorn workers (2–4 CPU cores)
- `celery_worker` — Horizontal scale for throughput
- `celery_beat` — Single instance (scheduler)
- `db` — PostgreSQL 15+ with WAL archiving
- `redis` — Redis 7+ with persistence (AOF)
- `nginx` — TLS termination, rate limiting, static files, proxy

---

## 6. Scalability Considerations

| Component | Current | Scale Strategy |
|-----------|---------|----------------|
| API (FastAPI) | Single process | Horizontal: multiple Uvicorn workers behind nginx |
| Celery Workers | 1 | Horizontal: add workers; use prefetch multiplier |
| Database | SQLite / PG | Read replicas; connection pooling (PgBouncer) |
| Redis | Single | Sentinel / Cluster for HA |
| Storage | Local FS | S3 / MinIO / NFS with `STORAGE_DIR` mount |
| OCR | Sync in worker | Offload to dedicated GPU workers (future) |

---

## 7. Technology Stack Summary

| Layer | Technology | Version |
|-------|------------|---------|
| Language | Python | 3.11+ |
| Web Framework | FastAPI | 0.115+ |
| ORM | SQLAlchemy | 2.0+ |
| Migrations | Alembic | 1.13+ |
| Validation | Pydantic | 2.8+ |
| Auth | PyJWT + bcrypt | 2.8+ / 4.1+ |
| Templates | Jinja2 | 3.1+ |
| PDF Processing | PyMuPDF | 1.24+ |
| OCR | Tesseract + pytesseract | 5.x / 0.3.10+ |
| Image Processing | Pillow | 10.4+ |
| Tabular Data | Pandas + OpenPyXL | 2.2+ / 3.1+ |
| PDF Generation | ReportLab | 4.2+ |
| Queue | Celery + Redis | 5.4+ / 7+ |
| Testing | pytest + httpx | 8.3+ / 0.27+ |
| Frontend | Chart.js + Custom CSS | — |

---

## 8. Directory Structure (Runtime)

```
docuflow/
├── app/
│   ├── api/              # Route handlers
│   ├── models/           # SQLAlchemy models
│   ├── schemas/          # Pydantic request/response
│   ├── services/         # Business logic
│   ├── processors/       # File-type pipelines
│   ├── extractors/       # Pattern extraction
│   ├── validators/       # Validation engine
│   ├── report_generators/# Excel/PDF output
│   ├── tasks/            # Celery tasks
│   ├── templates/        # Jinja2 HTML
│   ├── static/           # CSS, JS, images
│   ├── config.py         # Settings (env-driven)
│   ├── database.py       # Engine, Session, Base
│   └── main.py           # FastAPI app factory
├── migrations/           # Alembic versions
├── tests/                # pytest suites
├── scripts/              # init_db, seed_data
├── storage/              # Runtime: uploads/, reports/
├── samples/              # Test fixtures
├── team_contributions/   # M2-M6 workspaces
└── docs/                 # Architecture, schema, API ref
```

---

## 9. Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| SQLite default for dev | Zero-config onboarding; Alembic migrations work identically on PG |
| JWT in cookie + header | SPA-friendly (cookie) + API-client-friendly (header) |
| Celery + Redis | Mature, observable, supports retries/scheduling/result backend |
| JSONB for extracted_data | Flexible schema per document type; queryable in PG |
| SHA-256 deduplication | Prevents duplicate processing; low collision risk |
| Confidence scoring | Enables auto-approve threshold; reviewer prioritization |
| RBAC at dependency level | Centralized, testable, declarative on routes |
| Structured logging + AuditLog | Compliance-ready; debugging without PII leakage |

---

## 10. Future Extensibility Points

1. **Plugin processors** — Register new `BaseProcessor` subclasses dynamically
2. **Custom extraction rules** — User-defined regex/field configs in DB
3. **Webhook notifications** — On job complete/failed (add to `ProcessingJob` callbacks)
4. **Multi-tenancy** — Add `organization_id` to all models; row-level security
5. **Refresh tokens** — Extend auth with sliding session
6. **Async file upload** — Chunked upload for >100MB files
7. **GPU-accelerated OCR** — Dedicated worker pool with `onnxruntime-gpu`

---

*Generated from codebase inspection and PRD. Update when architecture evolves.*