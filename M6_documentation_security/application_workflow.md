# DocuFlow — Application Workflow Documentation

> **Complete technical workflows for all core user journeys (Workflows A–D from PRD §11)**
> **Based on:** Codebase inspection, API routes, service layer, database models
> **Date:** 2026-11-29

---

## Workflow A: Upload and Process a Document

### Sequence Diagram

```
User                    Frontend                    API                    Database              Celery Worker
  │                        │                          │                       │                      │
  │ 1. Login               │                          │                       │                      │
  │───────────────────────▶│                          │                       │                      │
  │                        │ 2. POST /api/auth/login  │                       │                      │
  │                        │─────────────────────────▶│                       │                      │
  │                        │                          │ 3. Verify credentials │                      │
  │                        │                          │──────────────────────▶│                      │
  │                        │                          │ 4. User + JWT         │                      │
  │                        │◀─────────────────────────│                       │                      │
  │ 5. JWT + Cookie        │                          │                       │                      │
  │◀───────────────────────│                          │                       │                      │
  │                        │                          │                       │                      │
  │ 6. Upload Document     │                          │                       │                      │
  │───────────────────────▶│                          │                       │                      │
  │                        │ 7. POST /api/documents/  │                       │                      │
  │                        │    upload                │                       │                      │
  │                        │─────────────────────────▶│                       │                      │
  │                        │                          │ 8. Validate file      │                      │
  │                        │                          │    (magic bytes, size)│                      │
  │                        │                          │ 9. SHA-256 checksum   │                      │
  │                        │                          │ 10. Check duplicate   │                      │
  │                        │                          │──────────────────────▶│                      │
  │                        │                          │ 11. Save to storage   │                      │
  │                        │                          │    (UUID filename)    │                      │
  │                        │                          │ 12. Create Document   │                      │
  │                        │                          │    record             │                      │
  │                        │                          │──────────────────────▶│                      │
  │                        │                          │ 13. AuditLog          │                      │
  │                        │                          │    DOCUMENT_UPLOADED  │                      │
  │                        │                          │──────────────────────▶│                      │
  │                        │ 14. 201 Created + Doc    │                       │                      │
  │                        │◀─────────────────────────│                       │                      │
  │ 15. Document listed    │                          │                       │                      │
  │◀───────────────────────│                          │                       │                      │
  │                        │                          │                       │                      │
  │ 16. Start Processing   │                          │                       │                      │
  │───────────────────────▶│                          │                       │                      │
  │                        │ 17. POST /api/processing/│                       │                      │
  │                        │    start                 │                       │                      │
  │                        │─────────────────────────▶│                       │                      │
  │                        │                          │ 18. Check active job  │                      │
  │                        │                          │ 19. Create Processing │                      │
  │                        │                          │    Job (QUEUED)       │                      │
  │                        │                          │──────────────────────▶│                      │
  │                        │                          │ 20. Enqueue Celery    │                      │
  │                        │                          │    task               │                      │
  │                        │                          │─────────────────────▶│                      │
  │                        │ 21. 201 Created + Job    │                       │                      │
  │                        │◀─────────────────────────│                       │                      │
  │                        │                          │                       │                      │
  │                        │                          │                       │ 22. Worker picks up  │
  │                        │                          │                       │    task              │
  │                        │                          │                       │ 23. Job → PROCESSING │
  │                        │                          │                       │──────────────────────▶│
  │                        │                          │                       │ 24. Route processor  │
  │                        │                          │                       │    by file type      │
  │                        │                          │                       │ 25. Extract content  │
  │                        │                          │                       │ 26. Pattern extract  │
  │                        │                          │                       │ 27. Validate         │
  │                        │                          │                       │ 28. Persist records  │
  │                        │                          │                       │ 29. Job → NEEDS_REVIEW│
  │                        │                          │                       │    / COMPLETED       │
  │                        │                          │                       │──────────────────────▶│
  │                        │                          │                       │                      │
  │ 30. Review Queue       │                          │                       │                      │
  │◀───────────────────────│                          │                       │                      │
  │                        │                          │                       │                      │
```

### Detailed Steps

| Step | Component | Action | Key Code Location |
|------|-----------|--------|-------------------|
| 1–5 | Auth | User login → JWT + HttpOnly cookie | `app/api/auth.py:14-60`, `app/services/auth_service.py` |
| 6–15 | Upload | File validation, SHA-256, dedup, storage, DB record, audit | `app/api/documents.py:62-130`, `app/services/document_service.py` |
| 16–21 | Job Creation | Active job check, create `ProcessingJob` (QUEUED), enqueue Celery | `app/api/processing.py:57-154`, `app/tasks/processing_tasks.py` |
| 22–29 | Processing | Worker executes `process_document_task` → processor → extractor → validator → persist | `app/services/processing_service.py`, `app/processors/`, `app/extractors/`, `app/validators/` |
| 30 | Review | Job appears in Review queue with `NEEDS_REVIEW` status | `app/api/reviews.py:233-250` |

### Processing Pipeline Detail

```
Document.file_type
       │
       ▼
┌──────────────────┐
│ get_processor()  │  (app/processors/__init__.py)
└────────┬─────────┘
         │
    ┌────┴────┬──────────┬──────────┐
    ▼         ▼          ▼          ▼
 PDFProc  ImageProc   CSVProc    ExcelProc
 (PyMuPDF) (Tesseract) (Pandas)   (OpenPyXL)
    │         │          │          │
    └─────────┴──────────┴──────────┘
             │
             ▼
    ┌──────────────────┐
    │ PatternExtractor │  (app/extractors/pattern_extractor.py)
    │ 13 field patterns│
    │ Normalization    │
    │ Confidence score │
    └────────┬─────────┘
             │
             ▼
    ┌──────────────────┐
    │ ValidationEngine │  (app/validators/engine.py)
    │ Required fields  │
    │ Format checks    │
    │ Consistency rules│
    │ Duplicate detect │
    └────────┬─────────┘
             │
             ▼
    ┌──────────────────┐
    │ Persist to DB    │
    │ ExtractedRecord  │
    │ ExtractedField   │
    │ ValidationResult │
    └──────────────────┘
```

---

## Workflow B: Generate Reports

### Sequence Diagram

```
User              Frontend              API                    Database              Report Generator
 │                   │                    │                      │                       │
 │ 1. Select job     │                    │                      │                       │
 │◀──────────────────│                    │                      │                       │
 │                   │                    │                      │                       │
 │ 2. POST /reports/ │                    │                      │                       │
 │    generate       │                    │                      │                       │
 │──────────────────▶│                    │                      │                       │
 │                   │ 3. Verify job      │                      │                       │
 │                   │    COMPLETED +     │                      │                       │
 │                   │    approved recs   │                      │                       │
 │                   │───────────────────▶│                      │                       │
 │                   │ 4. Job + Records   │                      │                       │
 │                   │◀───────────────────│                      │                       │
 │                   │                    │                      │                       │
 │                   │ 5. Instantiate     │                      │                       │
 │                   │    Excel/PDF gen   │                      │                       │
 │                   │ 6. Generate file   │                      │                       │
 │                   │◀───────────────────│                      │                       │
 │                   │                    │                      │                       │
 │                   │ 7. Save to storage │                      │                       │
 │                   │    (UUID filename) │                      │                       │
 │                   │───────────────────▶│                      │                       │
 │                   │ 8. Created         │                      │                       │
 │                   │    GeneratedReport │                      │                       │
 │                   │    record          │                      │                       │
 │                   │◀───────────────────│                      │                       │
 │                   │ 9. AuditLog        │                      │                       │
 │                   │    REPORT_GENERATED│                      │                       │
 │                   │◀───────────────────│                      │                       │
 │                   │ 10. 201 + URL      │                      │                       │
 │                   │◀───────────────────│                      │                       │
 │ 11. Download URL  │                    │                      │                       │
 │◀──────────────────│                    │                      │                       │
 │                   │                    │                      │                       │
```

### Report Generation Detail

| Step | Component | Action |
|------|-----------|--------|
| 1–2 | Frontend → API | User selects job + format (Excel/PDF) |
| 3–4 | API | Verify job `COMPLETED`, fetch approved records |
| 5–6 | Generator | `ExcelReportGenerator.generate()` or `PDFReportGenerator.generate()` |
| 7–8 | Storage + DB | Save file to `storage/reports/`, create `GeneratedReport` record |
| 9 | Audit | Log `REPORT_GENERATED` with job_id, type, filename |
| 10–11 | Response | Return download URL |

**Excel Output** (`app/report_generators/excel_generator.py`):
- Sheet 1: Extracted Records (conditional formatting: green/yellow/red)
- Sheet 2: Summary KPIs
- Sheet 3: Validation Details
- Features: Frozen headers, auto-width, currency formatting, charts

**PDF Output** (`app/report_generators/pdf_generator.py`):
- Landscape orientation
- Cover page with metadata
- Color-coded validation table
- Page numbers, professional styling

---

## Workflow C: Scheduled Processing

### Sequence Diagram

```
Admin/Manager       Frontend              API                    Database              Celery Beat           Celery Worker
 │                      │                    │                      │                       │                   │
 │ 1. Create Schedule │                      │                      │                       │                   │
 │────────────────────▶│                      │                      │                       │                   │
 │                      │ 2. POST /schedules │                      │                       │                   │
 │                      │───────────────────▶│                      │                       │                   │
 │                      │                    │ 3. Create            │                       │                   │
 │                      │                    │    ScheduledJob      │                       │                   │
 │                      │                    │────────────────────▶│                       │                   │
 │                      │ 4. 201 Created     │                      │                       │                   │
 │                      │◀───────────────────│                      │                       │                   │
 │                      │                    │                      │                       │                   │
 │                      │                    │                      │         ┌─────────────┴─────────────┐
 │                      │                    │                      │         │  (Every minute)           │
 │                      │                    │                      │         │  Celery Beat checks       │
 │                      │                    │                      │         │  due schedules            │
 │                      │                    │                      │         └─────────────┬─────────────┘
 │                      │                    │                      │                   │
 │                      │                    │                      │         5. run_scheduled_job_task
 │                      │                    │                      │         ┌───────────▶│
 │                      │                    │                      │         │ 6. Find latest matching doc
 │                      │                    │                      │         │    (by file_type filter)
 │                      │                    │                      │         │ 7. Create ProcessingJob
 │                      │                    │                      │         │    (traceable to schedule)
 │                      │                    │                      │         │ 8. Create ScheduledJobExecution
 │                      │                    │                      │         │ 9. Enqueue process_document_task
 │                      │                    │                      │         │    ┌───────▶│
 │                      │                    │                      │         │    │       │
 │                      │                    │                      │         │    │ 10. Same pipeline as Workflow A
 │                      │                    │                      │         │    │       │
 │                      │                    │                      │         │    │       │
 │                      │                    │                      │         │    │ 11. Update execution record
 │                      │                    │                      │         │    │       │
 │                      │                    │                      │         │    │ 12. Update next_run_at
 │                      │                    │                      │         │    │       │
```

### Schedule Configuration

```json
{
  "name": "Daily Invoice Processing",
  "schedule_type": "daily",
  "schedule_configuration": {
    "file_type": "pdf",
    "extraction_configuration": {
      "fields": ["invoice_number", "total_amount", "invoice_date", "due_date"]
    }
  },
  "is_active": true
}
```

### Schedule Types

| Type | `schedule_type` | `next_run_at` Update |
|------|-----------------|---------------------|
| Daily | `daily` | `+ 1 day` |
| Weekly | `weekly` | `+ 7 days` |
| Monthly | `monthly` | `+ 30 days` |
| Custom Cron | `cron` | Per cron expression (future) |

### Execution Tracking

- Every run creates `ScheduledJobExecution` linked to `ProcessingJob`
- Status: `SUCCESS` / `FAILED` with `error_summary`
- Visible in Schedule detail view

---

## Workflow D: Failed Job Recovery

### Sequence Diagram

```
Worker                              Database                      Manager (UI)
 │                                     │                              │
 │ 1. Task fails (exception)           │                              │
 │ 2. Job → FAILED                     │                              │
 │    error_summary logged             │                              │
 │    retry_count incremented          │                              │
 │    ProcessingLog: ERROR             │                              │
 │────────────────────────────────────▶│                              │
 │                                     │                              │
 │                                     │         (if retries < 3)     │
 │                                     │         3. Celery retry      │
 │                                     │         (60s, 120s, 240s)    │
 │                                     │         ┌──────────────────┐ │
 │                                     │         │  Worker retries  │ │
 │                                     │         │  process_document│ │
 │                                     │         └────────┬─────────┘ │
 │                                     │              │             │
 │                                     │              ▼             │
 │                                     │         4. Success?        │
 │                                     │         │                  │
 │                                     │         ▼                  │
 │                                     │    ┌─────┐                 │
 │                                     │    │ YES │──▶ Job COMPLETED │
 │                                     │    └──┬──┘                 │
 │                                     │       │ NO                 │
 │                                     │       ▼                    │
 │                                     │    Retries exhausted?      │
 │                                     │    ┌─────┐                 │
 │                                     │    │ YES │──▶ Job FAILED    │
 │                                     │    └──┬──┘   (permanent)   │
 │                                     │       │                    │
 │                                     │       ▼                    │
 │                                     │    5. Manager sees FAILED  │
 │                                     │       │                    │
 │                                     │       ▼                    │
 │                                     │◀───────────────────────────│
 │                                     │ 6. Clicks "Retry"          │
 │                                     │ 7. POST /jobs/{id}/retry   │
 │                                     │───────────────────────────▶│
 │                                     │ 8. Job → QUEUED            │
 │                                     │    retry_count++           │
 │                                     │    error_summary = NULL    │
 │                                     │ 9. Enqueue new task        │
 │                                     │    ┌─────────────────┐     │
 │                                     │    │ Worker processes  │     │
 │                                     │    └────────┬────────┘     │
 │                                     │         │                │
 │                                     │         ▼                │
 │                                     │    Success/FAILED        │
 │                                     │                              │
```

### Retry Policy

| Attempt | Delay | Max Retries |
|---------|-------|-------------|
| 1 | 60 seconds | 3 total |
| 2 | 120 seconds | |
| 3 | 240 seconds | |

**Code** (`app/tasks/processing_tasks.py:10-30`):
```python
@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_document_task(self, job_id: int):
    try:
        service = ProcessingService(db)
        job = service.execute_job(job_id)
        if job.status == JobStatus.FAILED:
            raise RuntimeError(f"Processing failed: {job.error_summary}")
    except Exception as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc)
```

### Manual Retry (Manager Action)

1. Manager views **Processing Jobs** → filters `FAILED`
2. Clicks **Retry** on job row
3. `POST /api/processing/jobs/{id}/retry`
4. Job status → `QUEUED`, `retry_count++`, `error_summary` cleared
5. New Celery task enqueued
6. Full audit trail: `JOB_RETRIED` log + `AuditLog`

---

## Additional Workflows

### Workflow E: Field Review & Correction

```
1. Manager opens Review page (job with NEEDS_REVIEW)
2. GET /api/reviews/jobs/{job_id} → returns all records, fields, validation
3. Manager clicks field value → inline edit mode
4. PUT /api/reviews/fields/{field_id} with new value
5. ReviewService:
   - Normalizes new value
   - Sets confidence=1.0, source="manual_correction"
   - Re-runs validation on entire record
   - Updates field + record validation status
   - Creates AuditLog: FIELD_MANUAL_CORRECTION (old/new values)
6. UI updates instantly with new validation state
7. Manager approves record → POST /api/reviews/records/{id}/approve
8. Record.is_approved = true, job may advance to COMPLETED
```

### Workflow F: User Management (Admin)

```
1. Admin → User Management page
2. GET /api/users → list all users
3. POST /api/users → create new user (email, password, role)
4. PUT /api/users/{id} → update role, active status, password
5. DELETE /api/users/{id} → deactivate (soft delete via is_active=false)
6. All actions logged to AuditLog: USER_CREATED, USER_UPDATED, USER_DEACTIVATED
```

---

## Status State Machines

### ProcessingJob Status Flow

```
QUEUED → PROCESSING → EXTRACTED → NEEDS_REVIEW → COMPLETED
                │           │              │
                │           │              └─(auto if all VALID)─▶ COMPLETED
                │           │
                │           └─(validation issues)──▶ NEEDS_REVIEW
                │
                └─(exception)──▶ FAILED ──(retry)──▶ QUEUED
                                      │
                                      └─(max retries)──▶ FAILED (permanent)
```

### ExtractedRecord Status Flow

```
NEEDS_REVIEW → (edit/approve) → APPROVED (is_approved=true)
                    │
                    └─(force override) → APPROVED (with override flag)
```

### Document UploadStatus Flow

```
PENDING → STORED
    │
    └─(validation fail) → REJECTED
    └─(storage fail) → FAILED
```

---

## Error Handling Matrix

| Failure Point | Detection | Response | Recovery |
|---------------|-----------|----------|----------|
| Upload: invalid file | Magic bytes, size, extension | HTTP 400, no DB record | User fixes file |
| Upload: duplicate | SHA-256 match | HTTP 409, existing doc ID | Use existing |
| Processing: OCR missing | Tesseract exception | Extracted text = error msg, confidence=0 | Install Tesseract |
| Processing: exception | Try/catch in service | Job FAILED, error_summary logged | Auto-retry (3×) or manual retry |
| Validation: rule fail | ValidationEngine | Field status INVALID/WARNING | Manual correction in Review |
| Report generation: fail | Try/catch in generator | HTTP 500, no partial report | Check logs, retry |
| Scheduled job: no doc | Query returns none | Execution SKIPPED, logged | Upload matching document |

---

*Generated from codebase inspection. Update when workflows evolve.*
