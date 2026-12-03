# DocuFlow — Document Processing Workflow

> **Complete lifecycle of a document from upload through report generation**

---

## 1. Workflow Overview

```
┌──────────┐   ┌──────────┐   ┌────────────┐   ┌────────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│  UPLOAD  │──▶│  QUEUED  │──▶│ PROCESSING │──▶│ EXTRACTION │──▶│VALIDATION│──▶│  REVIEW  │──▶│ APPROVED │
│          │   │  (Job)   │   │  (Celery)  │   │  (Pipeline)│   │ (Engine) │   │ (Human)  │   │ (Ready)  │
└──────────┘   └──────────┘   └────────────┘   └────────────┘   └────────────┘   └──────────┘   └────┬─────┘
                                                                                                        │
                                                                                                        ▼
                                                                                               ┌──────────────┐
                                                                                               │   REPORTS    │
                                                                                               │ (Excel/PDF)  │
                                                                                               └──────────────┘
```

---

## 2. Stage-by-Stage Detail

### Stage 1: Document Upload (`POST /api/documents/upload`)

**User Action:** Drag-and-drop or browse file via Documents → Upload

**Backend Processing:**
1. **File Validation**
   - Extension check against allowlist: `.pdf`, `.png`, `.jpg`, `.jpeg`, `.tiff`, `.csv`, `.xlsx`
   - Size enforcement: `MAX_UPLOAD_SIZE_MB` (default 20MB)
   - Empty file rejection

2. **Magic Byte / MIME Validation** (`document_service.validate_file_content()`)
   ```
   PDF    → %PDF-
   PNG    → \x89PNG\r\n\x1a\n
   JPEG   → \xff\xd8\xff or \xff\xd8
   TIFF   → II*\x00 or MM\x00*
   XLSX   → PK\x03\x04 (ZIP/OpenXML)
   CSV    → UTF-8 or Latin-1 decodable text
   ```

3. **SHA-256 Checksum** (`document_service.calculate_sha256()`)
   - Computed on full file content
   - Database lookup for duplicates
   - Returns `409 Conflict` if duplicate found

4. **Secure Storage** (`document_service.save_uploaded_file()`)
   - Filename: `uuid4().hex + original_extension`
   - Path: `STORAGE_DIR/uploads/{uuid}{ext}`
   - No user-controlled paths

5. **Database Record** (`Document` model)
   ```python
   Document(
       uploaded_by=current_user.id,
       original_filename="invoice.pdf",
       stored_filename="a1b2c3d4.pdf",
       file_type="pdf",
       file_size=1024567,
       checksum="sha256...",
       storage_reference="/app/storage/uploads/a1b2c3d4.pdf",
       upload_status=UploadStatus.STORED
   )
   ```

6. **Audit Log** (`AuditLog` model)
   - Action: `DOCUMENT_UPLOADED`
   - Entity: Document, ID, checksum, size, type

---

### Stage 2: Job Creation (`POST /api/processing/start`)

**User Action:** Click "Process" on uploaded document, optionally configure extraction fields

**Backend Processing:**
1. **Duplicate Job Prevention** — Checks for existing `QUEUED`/`PROCESSING` job for same document
2. **Processing Type Detection**
   ```
   file_type="pdf"       → "pdf_digital" (auto-detects scanned pages)
   file_type in [png,jpg,tiff] → "image"
   file_type="csv"       → "csv"
   file_type="xlsx"      → "excel"
   ```
3. **Job Record** (`ProcessingJob` model)
   ```python
   ProcessingJob(
       document_id=doc.id,
       created_by=user.id,
       processing_type="pdf_digital",  # or "auto"
       extraction_configuration={"fields": ["invoice_number", "total_amount", ...]},
       status=JobStatus.QUEUED,
       retry_count=0
   )
   ```
4. **Initial Log** (`ProcessingLog`) — `JOB_CREATED`
5. **Audit Log** — `JOB_CREATED`

---

### Stage 3: Async Processing (Celery Worker)

**Trigger:** `process_document_task` enqueued to Redis queue

**Task Flow** (`app/tasks/processing_tasks.py` → `ProcessingService.execute_job()`):

#### 3.1 Job Status: `PROCESSING`
- `started_at = now`
- Log: `PROCESSING_STARTED`

#### 3.2 Pipeline Routing (`get_processor(file_type)`)
| File Type | Processor | Key Libraries |
|-----------|-----------|---------------|
| pdf / pdf_digital | `PDFProcessor` | PyMuPDF (fitz) |
| png / jpg / tiff / image | `ImageProcessor` | Pillow + pytesseract |
| csv | `CSVProcessor` | Pandas |
| xlsx / excel | `ExcelProcessor` | Pandas + OpenPyXL |

#### 3.3 Format-Specific Extraction

**Digital PDF (`pdf_processor.py`):**
- Opens with PyMuPDF
- Extracts text from each page via `page.get_text("text")`
- **Scanned page detection:** If `< 40 chars` extracted → renders page to 200 DPI PNG → OCR via Tesseract
- Returns: `{"raw_text": "...", "pages": [...], "metadata": {...}}`

**Images / Scanned PDFs (`image_processor.py`):**
- Pillow: Grayscale → Contrast 1.8x → Sharpen → Threshold (180)
- Tesseract: `image_to_string()` + `image_to_data()` for word-level confidence
- Returns: `{"raw_text": "...", "pages": [...], "metadata": {...}}`

**CSV (`csv_processor.py`):**
- Pandas `read_csv()` with UTF-8 → Latin-1 fallback
- Column header normalization
- Returns: `{"records": [...], "metadata": {"columns": [...], "total_rows": N}}`

**Excel (`excel_processor.py`):**
- Pandas `ExcelFile` → reads all sheets
- Preserves sheet name in `_sheet_name` field
- Returns: `{"records": [...], "metadata": {"sheet_names": [...], "total_rows": N}}`

#### 3.4 Field Extraction (`PatternExtractor`)

**Text-based (PDF/Image):**
- Runs regex patterns for 13 field types:
  - `invoice_number`, `invoice_date`, `due_date`, `date`
  - `total_amount`, `tax_amount`, `currency`
  - `company_name`, `email`, `phone`, `full_name`, `document_reference`
- Each pattern has `anchor` flag (contextual match = higher confidence)
- Normalization: dates → ISO 8601, amounts → float, currency → ISO code, phones → E.164

**Tabular (CSV/Excel):**
- Column name fuzzy matching against known aliases
- Direct value extraction per row
- Source marked as `"table"`

**Confidence Scoring** (`confidence.py`):
```
Confidence = 0.40 × pattern_strength + 0.40 × format_validity + 0.20 × source_reliability
- pattern_strength: anchored match=1.0, loose match=0.7
- format_validity: normalized successfully=1.0, partial=0.5, failed=0.0
- source_reliability: table=1.0, regex=0.9, OCR=0.8, derived=0.7
```

#### 3.5 Validation Engine (`ValidationEngine.validate_record()`)

Runs 4 categories of rules:

| Category | Rules |
|----------|-------|
| **Required** | `invoice_number`, `total_amount`, `invoice_date` or `date` |
| **Format** | Email (RFC 5322), Date (YYYY-MM-DD), Phone, Currency (positive float) |
| **Consistency** | `due_date ≥ invoice_date`, `tax_amount ≤ total_amount`, `total_amount > 0` |
| **Duplicate** | `invoice_number` uniqueness across all extracted records in DB |

**Output per field:**
```python
{
    "field_name": "total_amount",
    "rule": "FORMAT_NUMERIC",
    "status": "VALID",  # VALID, WARNING, INVALID, MISSING
    "message": "Valid positive numeric amount."
}
```

**Record-level status** (`compute_record_status()`):
```
INVALID > MISSING > WARNING > VALID
```

#### 3.6 Database Persistence
- Creates `ExtractedRecord` with `extracted_data` (JSONB), `validation_status`, `confidence_score`
- Creates `ExtractedField` rows per field with normalized values, confidence, source
- Creates `ValidationResult` rows per rule
- Job status: `NEEDS_REVIEW` (if any WARNING/INVALID/MISSING) or `COMPLETED` (all VALID)
- Log: `EXTRACTION_COMPLETED` or `PROCESSING_FAILED`

---

### Stage 4: Human Review (`GET /api/reviews/queue`, `GET /api/reviews/jobs/{id}`)

**User Action:** Processing → Review & Approvals → Click job

**Review Interface Shows:**
- Document preview (if PDF/image)
- Extracted records as editable table
- Per-field: original value, normalized value, confidence %, source, validation status (color-coded)
- Validation messages

**Inline Editing** (`PUT /api/reviews/fields/{field_id}`):
1. User edits value → sent to `ReviewService.update_field_value()`
2. Normalization re-applied
3. Confidence set to `1.0` (human-verified), source = `"manual_correction"`
4. **Live re-validation** — entire record re-validated
5. Audit log: `FIELD_MANUAL_CORRECTION` with old/new values
6. UI updates instantly

**Bulk Approve** (`POST /api/reviews/jobs/{job_id}/approve`):
- All records marked `is_approved = true`
- Job status → `COMPLETED`
- Audit: `JOB_APPROVED`

**Force Override** (`POST /api/reviews/records/{id}/approve?force_override=true`):
- Allows approving INVALID/MISSING records
- Logged with `force_override: true` in audit
- Requires Processing Manager or Admin

---

### Stage 5: Report Generation (`POST /api/reports/generate`)

**User Action:** Reports → Select job → Export Excel / Export PDF

**Excel Generator** (`excel_generator.py` — OpenPyXL):
- **Sheet 1: Extracted Records** — formatted table with conditional formatting
  - Green: VALID, Yellow: WARNING, Red: INVALID/MISSING
  - Frozen header, auto-width columns, currency formatting
- **Sheet 2: Summary KPIs** — counts by status, confidence distribution
- **Sheet 3: Validation Details** — per-field rule results
- Saved: `storage/reports/report_job_{id}_{uuid}.xlsx`

**PDF Generator** (`pdf_generator.py` — ReportLab):
- Landscape orientation
- Cover: Job metadata, document info, generation timestamp
- Table: Records with validation status (color-coded)
- Summary footer
- Page numbers
- Saved: `storage/reports/report_job_{id}_{uuid}.pdf`

**Database:** `GeneratedReport` record linked to job, user, file path

---

### Stage 6: Report Download (`GET /api/reports/{id}/download`)

**Security Checks:**
1. RBAC: Viewer can download reports from jobs they have access to
2. Path traversal: `Path(report.storage_reference).resolve()` must be within `STORAGE_DIR`
3. File existence verified
4. Streams with `Content-Disposition: attachment; filename="..."`

---

## 3. Error Handling & Retry Logic

| Failure Point | Behavior |
|---------------|----------|
| Upload validation fail | HTTP 400, no DB record |
| Duplicate checksum | HTTP 409, existing document ID returned |
| Celery task exception | Job status `FAILED`, `error_summary` logged, retry up to 3× (exponential backoff) |
| OCR unavailable (Tesseract missing) | Extracted text = `[OCR Extraction Unavailable: ...]`, confidence = 0.0, job continues |
| Validation exception | Caught, logged, job `FAILED` |
| Report generation fail | HTTP 500, error logged, no partial report saved |

**Retry Policy** (`app/tasks/processing_tasks.py`):
```python
@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_document_task(self, job_id):
    # On exception:
    if self.request.retries < self.max_retries:
        raise self.retry(exc=exc)  # 60s, 120s, 240s
```

---

## 4. Scheduled Job Processing

**Creation** (`POST /api/schedules`):
- Admin/Manager defines: name, type (daily/weekly/monthly/cron), file_type filter, extraction_config
- Stored in `ScheduledJob` with `next_run_at`

**Execution** (`run_scheduled_job_task` — Celery Beat):
1. Finds latest matching document (by file_type)
2. Creates `ProcessingJob` (traceable)
3. Creates `ScheduledJobExecution` record
4. Executes same pipeline as manual job
5. Updates `next_run_at` based on schedule_type
6. Logs execution status

---

## 5. Status State Machine

```
Document: PENDING → STORED → (FAILED/REJECTED)
                │
                ▼
ProcessingJob: QUEUED → PROCESSING → EXTRACTED → NEEDS_REVIEW → COMPLETED
                     │              │           │
                     │              │           └─(auto-approve if all VALID)─▶ COMPLETED
                     │              └─(exception)─▶ FAILED ──(retry)──▶ QUEUED
                     └─(duplicate active)──▶ 409 Conflict
```

**ExtractedRecord:** `NEEDS_REVIEW` → (edit/approve) → `COMPLETED` / `APPROVED`

---

## 6. Key Design Guarantees

| Guarantee | Implementation |
|-----------|----------------|
| **No duplicate processing** | SHA-256 checksum + active job check |
| **Traceability** | Every stage logs to `ProcessingLog` + `AuditLog` |
| **Audit trail** | Field edits: old/new values, user, timestamp, IP |
| **RBAC enforcement** | Dependency injection on every route |
| **Path safety** | UUID filenames + `resolve()` boundary checks |
| **Data integrity** | SQLAlchemy transactions, cascade deletes, FK constraints |
| **Confidence transparency** | Mathematical formula, not arbitrary |
| **Graceful degradation** | OCR failure → continues with text extraction |

---

## 7. Configuration Points

| Setting | Location | Default |
|---------|----------|---------|
| Max upload size | `.env` → `MAX_UPLOAD_SIZE_MB` | 20 MB |
| Allowed extensions | `document_service.py` | PDF, PNG, JPG, TIFF, CSV, XLSX |
| Confidence threshold for auto-approve | `processing_service.py` | All fields VALID |
| Celery retry count | `processing_tasks.py` | 3 |
| Retry delays | `processing_tasks.py` | 60s, 120s, 240s |
| Tesseract path | `.env` → `TESSERACT_CMD` | `tesseract` (PATH) |
| OCR DPI | `pdf_processor.py` | 200 |
| Image preprocessing | `image_processor.py` | Contrast 1.8, Threshold 180 |

---

*Generated from codebase inspection. Update when workflows evolve.*