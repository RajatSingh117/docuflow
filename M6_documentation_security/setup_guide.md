# DocuFlow — Complete Setup & Installation Guide

> **Verified on:** Ubuntu 22.04 / Linux (tested in fresh venv)  
> **Last tested:** 2026-11-29  
> **Python version:** 3.11+ (tested with 3.14)

---

## 1. Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.11+ | Use `python3 --version` to verify |
| pip | 22+ | Bundled with Python |
| Git | 2.30+ | For cloning |
| Redis | 7+ | **Required for Celery workers/beat** (optional for basic API) |
| PostgreSQL | 15+ | **Required for production**; SQLite used by default for dev |
| Tesseract OCR | 5+ | **Required for OCR pipeline** (scanned PDFs/images) |
| Poppler utils | 22+ | Required for PDF rendering (some OCR workflows) |

### Install System Dependencies (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip git redis-server postgresql postgresql-contrib tesseract-ocr libtesseract-dev poppler-utils
```

> **Note:** Tesseract language packs: `sudo apt install tesseract-ocr-eng tesseract-ocr-hin` (add as needed)

### Verify Installations

```bash
python3 --version    # 3.11.x or higher
redis-server --version  # 7.x
tesseract --version     # 5.x
psql --version          # 15+
```

---

## 2. Clone Repository

```bash
git clone https://github.com/RajatSingh117/docuflow.git
cd docuflow
```

---

## 3. Create & Activate Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
# Windows: .\venv\Scripts\activate
```

Verify: `(venv) $` prefix appears in prompt.

---

## 4. Install Python Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

**Expected:** All packages install without errors (see `requirements.txt` for full list).

> **Troubleshooting:** If `pymupdf` fails, ensure system deps: `sudo apt install libmupdf-dev` (or use `pip install --no-binary pymupdf pymupdf`)

---

## 5. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` with your settings (see [environment_variables.md](environment_variables.md) for full reference).

### Minimum Required for Local Development

```env
# Server
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000
SECRET_KEY=your-secure-random-secret-key-min-32-chars
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Database (SQLite for zero-config dev)
DATABASE_URL=sqlite:///./docuflow.db

# Storage
STORAGE_DIR=./storage
MAX_UPLOAD_SIZE_MB=20

# Redis (required for Celery)
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# OCR
TESSERACT_CMD=tesseract
```

> **Generate a secure SECRET_KEY:**
> ```bash
> python3 -c "import secrets; print(secrets.token_urlsafe(32))"
> ```

---

## 6. Initialize Database

```bash
python scripts/init_db.py
```

**Expected output:**
```
Creating all database tables...
Database tables created successfully.
Seeded default Admin: admin@docuflow.com (Admin@123456)
Seeded default Manager: manager@docuflow.com (Manager@123456)
Seeded default Viewer: viewer@docuflow.com (Viewer@123456)
Default accounts initialized successfully.
```

This creates:
- SQLite database `docuflow.db` (or PostgreSQL if configured)
- All tables via SQLAlchemy `Base.metadata.create_all()`
- Three default users with roles: **Admin**, **Processing Manager**, **Viewer**

### For PostgreSQL (Production-like)

1. Create database & user:
   ```bash
   sudo -u postgres psql -c "CREATE DATABASE docuflow_db;"
   sudo -u postgres psql -c "CREATE USER docuflow_user WITH PASSWORD 'secure_password';"
   sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE docuflow_db TO docuflow_user;"
   ```

2. Update `.env`:
   ```env
   DATABASE_URL=postgresql://docuflow_user:secure_password@localhost:5432/docuflow_db
   ```

3. Run migrations (Alembic):
   ```bash
   alembic upgrade head
   ```

4. Then run `python scripts/init_db.py`

---

## 7. Start Redis (Required for Background Workers)

```bash
# Option 1: System service (if installed via apt)
sudo systemctl start redis-server

# Option 2: Manual foreground (for testing)
redis-server

# Option 3: Docker (if preferred)
docker run -d -p 6379:6379 redis:7-alpine
```

Verify: `redis-cli ping` → `PONG`

---

## 8. Run Application (Development)

### Terminal 1: FastAPI Server

```bash
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Verify:** Open <http://localhost:8000/api/health>
```json
{"status":"healthy","app_name":"DocuFlow","environment":"development","database":"connected"}
```

**Login page:** <http://localhost:8000/login>

### Terminal 2: Celery Worker (Async Processing)

```bash
source venv/bin/activate
celery -A app.tasks.celery_app worker --loglevel=info
```

**Verify:** Worker starts, shows `celery@hostname ready.`

### Terminal 3: Celery Beat (Scheduled Tasks)

```bash
source venv/bin/activate
celery -A app.tasks.celery_app beat --loglevel=info
```

**Verify:** Beat scheduler starts, shows periodic tasks.

> **Note:** Worker + Beat are **optional** for basic API testing. Required for:
> - Document processing jobs
> - Scheduled/recurring processing
> - Background report generation

---

## 9. Generate Synthetic Test Data (Optional)

```bash
source venv/bin/activate
python scripts/seed_synthetic_data.py
```

Populates:
- `samples/pdfs/` — digital & scanned PDFs
- `samples/csv/` — CSV test files
- `samples/excel/` — XLSX test files
- `samples/images/` — PNG/JPG test images
- Uploads sample records to database for immediate testing

---

## 10. Run Test Suite

```bash
source venv/bin/activate
pytest -v
```

### Run Specific Suites

```bash
pytest tests/unit/ -v           # Unit tests
pytest tests/integration/ -v    # Integration tests
pytest tests/authorization/ -v  # RBAC/authorization tests
pytest tests/edge_cases/ -v     # Edge case tests
```

**Expected:** All tests pass (green).

---

## 11. Verify Core Workflows

### 11.1 Login & Dashboard

1. Open <http://localhost:8000/login>
2. Login as Admin: `admin@docuflow.com` / `Admin@123456`
3. Verify dashboard loads with KPI cards

### 11.2 Document Upload

1. Navigate to **Documents → Upload Document**
2. Drag/drop a test PDF from `samples/pdfs/`
3. Verify file appears in Documents list with status `UPLOADED`

### 11.3 Start Processing

1. Click **Process** on uploaded document
2. Select extraction configuration (or use default)
3. Job status: `QUEUED` → `PROCESSING` → `NEEDS_REVIEW` / `COMPLETED`

### 11.4 Review & Approve

1. Go to **Processing → Review & Approvals**
2. Open a record with `NEEDS_REVIEW`
3. Edit/correct extracted fields
4. Click **Approve** → status becomes `COMPLETED`

### 11.5 Generate Reports

1. Go to **Reports → Generated Reports**
2. Click **Export Excel** or **Export PDF** for approved job
3. Verify download starts, file opens correctly

### 11.6 Scheduled Jobs (Admin/Manager)

1. Go to **Schedules → Create Schedule**
2. Configure: name, type (daily/weekly/monthly/cron), extraction config
3. Save → appears in schedule list
4. Celery Beat triggers automatically at next run time

---

## 12. Common Issues & Fixes

| Issue | Cause | Fix |
|-------|-------|-----|
| `ModuleNotFoundError: pymupdf` | Missing system deps | `sudo apt install libmupdf-dev` then reinstall |
| `Tesseract not found` | Tesseract not in PATH | `which tesseract` → ensure `/usr/bin/tesseract`; add to `.env`: `TESSERACT_CMD=/usr/bin/tesseract` |
| `Redis connection refused` | Redis not running | `redis-server` or `sudo systemctl start redis-server` |
| `Database locked` (SQLite) | Concurrent access | Use PostgreSQL for multi-process; ensure only one worker |
| `Alembic: Target database not up to date` | Migration mismatch | `alembic upgrade head` after DB URL change |
| `Permission denied: storage/uploads` | Directory permissions | `chmod -R 755 storage/` |
| `Celery worker not picking tasks` | Wrong broker URL | Check `CELERY_BROKER_URL` in `.env` matches Redis |

---

## 13. Directory Structure After Setup

```
docuflow/
├── venv/                    # Virtual environment (gitignored)
├── storage/                 # Created at runtime
│   ├── uploads/             # Uploaded files (UUID names)
│   └── reports/             # Generated reports
├── docuflow.db              # SQLite DB (gitignored)
├── .env                     # Your config (gitignored)
├── app/                     # Application code
├── migrations/              # Alembic migrations
├── tests/                   # Test suite
├── scripts/                 # Utility scripts
├── samples/                 # Sample documents (after seed)
├── team_contributions/      # M2-M6 workspaces
└── docs/                    # Architecture docs
```

---

## 14. Next Steps

- Read [user_guide.md](user_guide.md) for detailed usage
- Review [system_architecture.md](system_architecture.md) for technical overview
- See [deployment_guide.md](deployment_guide.md) for production deployment
- Check [security_checklist.md](security_checklist.md) for security verification

---

## 15. Support

If setup fails:
1. Check Python version ≥ 3.11
2. Verify all system dependencies installed
3. Ensure `.env` matches your environment
4. Check logs: `uvicorn` output, Celery worker logs, Redis logs
5. Run `pytest tests/ -v` to isolate issues

**Do not commit:** `venv/`, `.env`, `docuflow.db`, `storage/`, `__pycache__/`, `*.pyc`