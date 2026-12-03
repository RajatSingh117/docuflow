# DocuFlow — Environment Variables Reference

> **Source:** `app/config.py` (Settings class) + `.env.example`  
> **Last reviewed:** 2026-11-29  
> **Security note:** **Never commit actual secrets.** This document describes variables only.

---

## Quick Reference Table

| Variable | Required | Default | Sensitive | Description |
|----------|----------|---------|-----------|-------------|
| `APP_ENV` | No | `development` | No | Runtime environment: `development`, `staging`, `production` |
| `APP_HOST` | No | `0.0.0.0` | No | Bind address for Uvicorn |
| `APP_PORT` | No | `8000` | No | Port for Uvicorn |
| `SECRET_KEY` | **Yes** | (insecure default) | **YES** | JWT signing key — **must be 32+ random chars in production** |
| `ALGORITHM` | No | `HS256` | No | JWT algorithm (keep HS256 or RS256) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `1440` | No | Access token TTL (default 24h) |
| `DATABASE_URL` | **Yes** | `sqlite:///./docuflow.db` | **YES** | SQLAlchemy connection string |
| `STORAGE_DIR` | No | `./storage` | No | Base directory for uploads & reports |
| `MAX_UPLOAD_SIZE_MB` | No | `20` | No | Max upload size in MB |
| `REDIS_URL` | For Celery | `redis://localhost:6379/0` | No | Redis connection for Celery broker/result backend |
| `CELERY_BROKER_URL` | For Celery | `redis://localhost:6379/0` | No | Celery broker URL (usually same as REDIS_URL) |
| `CELERY_RESULT_BACKEND` | For Celery | `redis://localhost:6379/0` | No | Celery result backend URL |
| `TESSERACT_CMD` | For OCR | `tesseract` | No | Path to tesseract binary |

---

## Detailed Descriptions

### Application Core

#### `APP_ENV`
- **Values:** `development` \| `staging` \| `production`
- **Effect:** Controls debug logging, error detail exposure, CORS strictness
- **Production:** Must be `production`

#### `APP_HOST` / `APP_PORT`
- **Default:** `0.0.0.0:8000`
- **Production:** Behind reverse proxy (nginx), typically `127.0.0.1:8000`

#### `SECRET_KEY` ⚠️ **CRITICAL**
- **Purpose:** Signs JWT access tokens, session cookies, CSRF tokens
- **Requirements:**
  - Minimum 32 characters (256 bits)
  - Cryptographically random
  - Unique per environment
  - Rotated periodically
- **Generate:**
  ```bash
  python3 -c "import secrets; print(secrets.token_urlsafe(32))"
  ```
- **Never:** Use default, share across envs, commit to git, log

#### `ALGORITHM`
- **Default:** `HS256` (symmetric)
- **Alternative:** `RS256` (asymmetric) — requires `JWT_PRIVATE_KEY` / `JWT_PUBLIC_KEY` (not currently implemented)
- **Recommendation:** Keep `HS256` with strong `SECRET_KEY`

#### `ACCESS_TOKEN_EXPIRE_MINUTES`
- **Default:** `1440` (24 hours)
- **Range:** 15–10080 (1 week)
- **Security:** Shorter = more secure, worse UX
- **Production suggestion:** `60` (1 hour) + refresh token flow (not yet implemented)

---

### Database

#### `DATABASE_URL` ⚠️ **SENSITIVE**
- **Format:** SQLAlchemy 2.0 connection string
- **Examples:**
  ```env
  # SQLite (dev only)
  DATABASE_URL=sqlite:///./docuflow.db

  # PostgreSQL (production)
  DATABASE_URL=postgresql://user:pass@host:5432/dbname

  # PostgreSQL with SSL (managed DB)
  DATABASE_URL=postgresql://user:pass@host:5432/dbname?sslmode=require
  ```
- **Pooled connections:** Add `pool_pre_ping=true` for resilience
- **Never:** Commit credentials, use default in production

---

### Storage

#### `STORAGE_DIR`
- **Default:** `./storage`
- **Subdirectories created automatically:**
  - `storage/uploads/` — uploaded files (UUID filenames)
  - `storage/reports/` — generated Excel/PDF reports
- **Permissions:** App user must have read/write
- **Production:** Mount persistent volume / network storage

#### `MAX_UPLOAD_SIZE_MB`
- **Default:** `20`
- **Enforced at:** FastAPI `File(..., max_size=...)` + nginx `client_max_body_size`
- **Range:** 1–100 MB (larger requires chunked upload — not implemented)

---

### Redis / Celery

#### `REDIS_URL`
- **Format:** `redis://[:password@]host:port/db`
- **Examples:**
  ```env
  # Local dev
  REDIS_URL=redis://localhost:6379/0

  # With password
  REDIS_URL=redis://:redispass@localhost:6379/0

  # Sentinel / Cluster (not tested)
  REDIS_URL=redis://sentinel-host:26379/0
  ```

#### `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND`
- **Default:** Same as `REDIS_URL`
- **Separate if:** Different Redis instances for broker vs results
- **Production:** Use dedicated Redis (not shared with cache)

---

### OCR

#### `TESSERACT_CMD`
- **Default:** `tesseract` (assumes in PATH)
- **Override if:** Non-standard install location
  ```env
  TESSERACT_CMD=/usr/local/bin/tesseract
  TESSERACT_CMD=/opt/homebrew/bin/tesseract  # macOS Homebrew
  ```
- **Verify:** `tesseract --version` in container/VM

---

## Environment-Specific Configurations

### Development (Local)
```env
APP_ENV=development
SECRET_KEY=dev-secret-key-not-for-production-use-only
DATABASE_URL=sqlite:///./docuflow.db
REDIS_URL=redis://localhost:6379/0
TESSERACT_CMD=tesseract
```

### Staging / CI
```env
APP_ENV=staging
SECRET_KEY=<generated-unique-key>
DATABASE_URL=postgresql://staging_user:pass@staging-db:5432/docuflow_staging
REDIS_URL=redis://staging-redis:6379/0
MAX_UPLOAD_SIZE_MB=10
```

### Production
```env
APP_ENV=production
APP_HOST=127.0.0.1
SECRET_KEY=<32+ char random, rotated quarterly>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
DATABASE_URL=postgresql://prod_user:strong_pass@prod-db:5432/docuflow_prod?sslmode=require
STORAGE_DIR=/var/lib/docuflow/storage
MAX_UPLOAD_SIZE_MB=20
REDIS_URL=redis://:strong_redis_pass@prod-redis:6379/0
CELERY_BROKER_URL=redis://:strong_redis_pass@prod-redis:6379/1
CELERY_RESULT_BACKEND=redis://:strong_redis_pass@prod-redis:6379/2
TESSERACT_CMD=/usr/bin/tesseract
```

---

## Validation Checklist (Pre-Deploy)

- [ ] `SECRET_KEY` is 32+ random chars, unique per env
- [ ] `DATABASE_URL` uses strong password, SSL in prod
- [ ] `REDIS_URL` has password in prod
- [ ] `APP_ENV=production` in prod
- [ ] `ACCESS_TOKEN_EXPIRE_MINUTES ≤ 60` in prod
- [ ] `STORAGE_DIR` points to persistent, backed-up volume
- [ ] `.env` file is **gitignored** (verify `.gitignore` contains `.env`)
- [ ] No secrets in Docker images (use runtime env injection)
- [ ] CI/CD injects secrets at deploy time (GitHub Actions secrets, etc.)

---

## Security Notes

| Risk | Mitigation |
|------|------------|
| Weak `SECRET_KEY` | Enforce minimum entropy in CI; reject default |
| `.env` committed | `.gitignore` + pre-commit hook (`detect-secrets`) |
| DB password in logs | Never log `DATABASE_URL`; use `settings.DATABASE_URL` only in code |
| Redis no auth | Enable `requirepass` in `redis.conf`; use TLS in prod |
| Token too long | Shorten `ACCESS_TOKEN_EXPIRE_MINUTES`; implement refresh tokens |

---

## Related Files

- `app/config.py` — Pydantic Settings class (source of truth)
- `.env.example` — Template for developers
- `.gitignore` — Must include `.env`, `*.db`, `storage/`
- `deployment_guide.md` — Production deployment with env injection