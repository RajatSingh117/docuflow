# DocuFlow — User Guide

> **Complete end-user manual for Administrators, Processing Managers, and Viewers**

---

## 1. Getting Started

### 1.1 Access the Application
- Open your browser to: `https://your-docuflow-domain.com` (or `http://localhost:8000` for local)
- You will be redirected to the login page

### 1.2 Default Accounts (Development)
| Role | Email | Password |
|------|-------|----------|
| Administrator | `admin@docuflow.com` | `Admin@123456` |
| Processing Manager | `manager@docuflow.com` | `Manager@123456` |
| Viewer | `viewer@docuflow.com` | `Viewer@123456` |

> **Important:** Change passwords immediately in production. Admin can create new users via User Management.

### 1.3 Navigation Overview
```
Sidebar (left)                    Top Bar (right)
┌─────────────────┐              ┌─────────────────────┐
│  DocuFlow  DF   │              │  Breadcrumb         │
├─────────────────┤              │  Current Time       │
│ ▸ Dashboard     │              │  User Avatar ▼      │
│ ▸ Documents     │              │    Profile          │
│   ▸ All Docs    │              │    Logout           │
│   ▸ Upload      │              └─────────────────────┘
│ ▸ Processing    │
│   ▸ Jobs        │
│   ▸ Review      │
│ ▸ Reports       │
│ ▸ Schedules     │
│ ▸ Analytics     │
│ ▸ Activity Logs │
│ ▸ User Mgmt*    │  * Admin only
│ ▸ Settings      │
└─────────────────┘
```

---

## 2. Role-Based Capabilities

| Feature | Admin | Processing Manager | Viewer |
|---------|-------|-------------------|--------|
| **Dashboard** | ✅ Full | ✅ Full | ✅ Read-only |
| **Upload Documents** | ✅ | ✅ | ❌ |
| **Start Processing** | ✅ | ✅ | ❌ |
| **Review & Edit Extractions** | ✅ | ✅ | ❌ |
| **Approve Records** | ✅ | ✅ | ❌ |
| **Generate Reports** | ✅ | ✅ | ❌ |
| **Download Reports** | ✅ | ✅ | ✅ (authorized) |
| **Create Scheduled Jobs** | ✅ | ✅ | ❌ |
| **Manage Schedules** | ✅ | ✅ (own) | ❌ |
| **View Analytics** | ✅ | ✅ | ✅ |
| **View Activity Logs** | ✅ | ❌ | ❌ |
| **User Management** | ✅ | ❌ | ❌ |
| **System Settings** | ✅ | ❌ | ❌ |

---

## 3. Core Workflows

### 3.1 Upload a Document
1. Click **Documents → Upload Document** in sidebar
2. Drag & drop file or click "Browse Files"
3. Supported formats: **PDF, PNG, JPG, JPEG, TIFF, CSV, XLSX**
4. Max size: **20 MB** (configurable)
5. Wait for upload confirmation → file appears in **All Documents**

**Validation performed automatically:**
- File type (magic bytes, not just extension)
- File size limit
- Duplicate detection (SHA-256 checksum)
- Corrupted file rejection

### 3.2 Process a Document
1. Go to **Documents → All Documents**
2. Find your document → click **Process** (play button)
3. Choose extraction configuration (or use defaults)
4. Click **Start Processing**
5. Job appears in **Processing → Processing Jobs** with status:
   - `QUEUED` → `PROCESSING` → `NEEDS_REVIEW` or `COMPLETED`

### 3.3 Review & Correct Extractions
1. Go to **Processing → Review & Approvals**
2. Click a job with status `NEEDS_REVIEW`
3. Review each extracted record:
   - **Green** = Valid
   - **Yellow** = Warning (needs attention)
   - **Red** = Invalid/Missing (must fix)
   - **Grey** = Pending review
4. Click any field value to edit inline
5. Press **Enter** or click away → auto-saves + re-validates instantly
6. Audit trail recorded for every change

### 3.4 Approve Records
**Single Record:**
- Click **Approve** on a record row
- If validation errors exist → prompted for **Force Override** (Manager/Admin only)

**Bulk Approve (All Records):**
- Click **Approve All** at top of review page
- Job status → `COMPLETED`
- Reports now available for generation

### 3.5 Generate Reports
1. Go to **Reports → Generated Reports**
2. Find a `COMPLETED` job → click **Export Excel** or **Export PDF**
3. File downloads automatically
4. Report saved in system for future access

**Excel Report Includes:**
- Summary KPIs (total records, valid/warning/invalid counts)
- Formatted data table with conditional formatting
- Validation details per field
- Frozen headers, currency formatting, auto-width columns

**PDF Report Includes:**
- Landscape layout for wide tables
- Cover page with job metadata
- Color-coded validation status
- Page numbers, professional styling

### 3.6 Scheduled Jobs (Admin/Manager)
1. Go to **Schedules → Create Schedule**
2. Configure:
   - **Name**: Descriptive name
   - **Frequency**: Daily / Weekly / Monthly / Custom Cron
   - **File Type Filter**: Process only PDFs, only CSVs, etc.
   - **Extraction Config**: Fields to extract
3. Save → appears in schedule list
4. Celery Beat triggers automatically at next run time
5. View execution history in schedule detail

---

## 4. Detailed Page Reference

### 4.1 Dashboard (`/`)
- **KPI Cards**: Total Documents, Processed, In Progress, Failed, Awaiting Review, Avg Time
- **Charts**: Uploads over time, Success vs Failure, File Type Distribution, Status Distribution
- **Recent Documents Table**: Quick access to latest uploads
- **Recent Jobs Table**: Latest processing activity

### 4.2 Documents → All Documents (`/documents`)
- Search by filename
- Filter by file type
- Sort by upload date
- Actions: View, Process, Download, Delete (Manager/Admin)

### 4.3 Documents → Upload (`/documents/upload`)
- Drag-and-drop zone with visual feedback
- Multiple file upload
- Progress indicators
- Validation error messages

### 4.4 Document Detail (`/documents/{id}`)
- Metadata: filename, type, size, checksum, uploader, upload date
- Associated processing jobs
- Download original file

### 4.5 Processing → Jobs (`/processing/jobs`)
- Filter by status: All, QUEUED, PROCESSING, NEEDS_REVIEW, COMPLETED, FAILED
- Pagination
- Actions: View Details, Retry (for FAILED)

### 4.6 Processing Job Detail (`/processing/jobs/{id}`)
- Job metadata: type, status, timing, duration, retries
- Execution logs (INFO/WARNING/ERROR)
- Extracted records summary
- Quick actions: Review, Generate Report, Retry

### 4.7 Review → Queue (`/processing/review`)
- Lists all jobs needing review
- Shows record count, validation status breakdown
- Direct link to review interface

### 4.8 Review Detail (`/processing/review/{job_id}`)
- Document preview (PDF/image)
- Editable extraction table
- Per-field confidence % and source
- Validation messages inline
- Approve/Force Override buttons

### 4.9 Reports (`/reports`)
- List of all generated reports
- Filter by type (Excel/PDF), job
- Download, delete actions
- "Generate New Report" form for completed jobs

### 4.10 Schedules (`/automation/schedules`)
- Create new schedule form
- List with status: Active/Paused
- Next run time, last execution
- Toggle active/pause, delete

### 4.11 Analytics (`/analytics`)
- **Performance by File Type**: Success rates, avg duration per format
- **Confidence Distribution**: High/Medium/Low confidence field counts
- **Validation Breakdown**: Valid/Warning/Invalid/Missing across all fields
- **Report Statistics**: Excel vs PDF generation counts
- **All Dashboard KPIs** (detailed)

### 4.12 Activity Logs (`/logs`) — Admin Only
- Paginated audit trail
- Columns: Timestamp, User, Action, Entity, Details, IP
- Filter by user, action, date range (future enhancement)

### 4.13 User Management (`/admin/users`) — Admin Only
- Create new users (name, email, password, role, active status)
- Edit existing users
- Deactivate/activate accounts
- View last login

### 4.14 Settings (`/settings`)
- Current user profile
- Database backend info (SQLite vs PostgreSQL)
- Application configuration display (non-sensitive)

---

## 5. Field Reference

### 5.1 Default Extraction Fields
| Field | Description | Validation |
|-------|-------------|------------|
| `invoice_number` | Unique invoice identifier | Required, duplicate check |
| `invoice_date` | Invoice issue date | Required, ISO format (YYYY-MM-DD) |
| `due_date` | Payment due date | Must be ≥ invoice_date |
| `date` | Generic date fallback | ISO format |
| `total_amount` | Grand total | Required, positive number |
| `tax_amount` | Tax/VAT/GST amount | Non-negative, ≤ total_amount |
| `currency` | Currency code (USD, EUR, etc.) | ISO 4217 or symbol |
| `company_name` | Vendor/customer name | Text |
| `email` | Contact email | RFC 5322 format |
| `phone` | Contact phone | E.164 format |
| `full_name` | Contact person name | Text |
| `document_reference` | PO/Reference number | Text |

### 5.2 Validation Status Meanings
| Status | Color | Meaning | Action |
|--------|-------|---------|--------|
| **VALID** | Green | All rules passed | Ready to approve |
| **WARNING** | Yellow | Minor issue (format, duplicate) | Review, usually OK |
| **INVALID** | Red | Rule violation (negative amount, bad date) | Must fix |
| **MISSING** | Red | Required field absent | Must provide |
| **NEEDS_REVIEW** | Grey | Overall record needs human check | Review all fields |

---

## 6. Tips & Best Practices

### 6.1 For Better Extraction Results
- **Digital PDFs** work best (text-based, not scanned)
- **Scanned documents**: Ensure 300+ DPI, good contrast, minimal skew
- **CSV/Excel**: Use clear column headers matching field names (e.g., "Invoice Number", "Total Amount")
- **Images**: Crop to document area, avoid shadows/glare

### 6.2 Review Efficiency
- Sort by **Validation Status** to see Invalid/Warning first
- Use **Confidence %** to prioritize: low confidence = higher review priority
- **Keyboard shortcuts**: Tab to next field, Enter to save, Escape to cancel

### 6.3 Report Generation
- Only **approved records** appear in reports
- Generate both Excel (for analysis) and PDF (for sharing/archival)
- Reports are **immutable** — regenerate if source data changes

### 6.4 Scheduled Jobs
- Use **file type filter** to avoid processing wrong documents
- Monitor **execution history** for failures
- **Pause** schedules during maintenance windows

---

## 7. Troubleshooting Common Issues

| Issue | Solution |
|-------|----------|
| "Duplicate document" error | File already uploaded (same content). Check Documents list. |
| Job stuck in `PROCESSING` | Check Celery worker running. View job logs for errors. |
| OCR not working | Ensure Tesseract installed: `tesseract --version`. Check `TESSERACT_CMD` in `.env`. |
| "Invalid file format" | File may be corrupted or wrong type. Try re-saving/exporting. |
| Report download fails | Verify storage volume mounted. Check nginx `client_max_body_size`. |
| Login fails | Check credentials. Admin can reset via User Management. |
| Slow processing | Add more Celery workers. Check Redis memory. |

---

## 8. Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `Tab` | Next editable field (review) |
| `Shift+Tab` | Previous field |
| `Enter` | Save field edit |
| `Escape` | Cancel edit |
| `Ctrl/Cmd + S` | Save all (review page) |
| `?` | Show help (future) |

---

## 9. Support & Feedback

- **Bug reports**: Create issue in GitHub repository
- **Feature requests**: Discuss with Admin/Team
- **Security concerns**: Email security@docuflow.example.com (configure in production)

---

*User Guide v1.0 — Update with each release. Last updated: 2026-11-29*