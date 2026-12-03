# DocuFlow — Deployment Guide

> **Production deployment requirements, architecture, and step-by-step instructions**

---

## 1. Deployment Architecture

### 1.1 Production Topology (Docker Compose)

```
┌─────────────────────────────────────────────────────────────────────┐
│                        EXTERNAL TRAFFIC                              │
│                    (HTTPS :443, HTTP :80 → redirect)                │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         NGINX REVERSE PROXY                          │
│  • TLS termination (Let's Encrypt / cert-manager)                   │
│  • Rate limiting (10 req/s /login, 100 req/s general)               │
│  • Static file serving (/static/)                                    │
│  • Proxy headers: X-Forwarded-For, X-Real-IP, X-Forwarded-Proto    │
│  • Health check endpoint (/api/health)                               │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
                    ┌────────────┼────────────┐
                    ▼            ▼            ▼
           ┌────────────┐ ┌────────────┐ ┌────────────┐
           │  WEB 1     │ │  WEB 2     │ │  WEB N     │
           │ Uvicorn    │ │ Uvicorn    │ │ Uvicorn    │
           │ workers=2  │ │ workers=2  │ │ workers=2  │
           └─────┬──────┘ └─────┬──────┘ └─────┬──────┘
                 │              │              │
                 └──────────────┼──────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌───────────────┐      ┌───────────────┐      ┌───────────────┐
│  POSTGRESQL   │      │    REDIS      │      │  STORAGE      │
│  Primary      │      │  Cluster/Sent │      │  (S3/MinIO/   │
│  + Read Repl. │      │  inel + AOF   │      │   NFS/EFS)    │
└───────────────┘      └───────────────┘      └───────────────┘
        │                       │
        ▼                       ▼
┌───────────────┐      ┌───────────────┐
│  CELERY       │      │  CELERY       │
│  WORKERS (xN) │      │  BEAT (x1)    │
└───────────────┘      └───────────────┘
```

### 1.2 Service Specifications

| Service | Replicas | Resources | Key Config |
|---------|----------|-----------|------------|
| **nginx** | 2+ | 0.5 CPU, 512 MB | TLS, rate limits, proxy |
| **web (FastAPI)** | 2-4 | 1-2 CPU, 1-2 GB | `APP_ENV=production`, `workers=2` |
| **celery_worker** | 2-8 | 1-2 CPU, 2-4 GB | `prefetch_multiplier=4`, `concurrency=4` |
| **celery_beat** | 1 | 0.5 CPU, 256 MB | Single instance (leader election) |
| **PostgreSQL** | 1 primary + 1-2 replicas | 2-4 CPU, 4-16 GB | `max_connections=200`, `shared_buffers=25% RAM` |
| **Redis** | 3 (Sentinel) or Cluster | 1-2 CPU, 2-8 GB | `maxmemory-policy=allkeys-lru`, AOF |
| **Storage** | N/A | N/A | S3/MinIO/NFS mounted at `/app/storage` |

---

## 2. Pre-Deployment Requirements

### 2.1 Infrastructure

| Requirement | Specification |
|-------------|---------------|
| **Container Orchestration** | Docker Compose (single host) / Kubernetes (multi-host) |
| **Compute** | 4+ vCPU, 8+ GB RAM minimum for all services |
| **Database** | PostgreSQL 15+ (managed: RDS, Cloud SQL, Azure DB) |
| **Cache/Queue** | Redis 7+ (managed: ElastiCache, Memorystore, Azure Cache) |
| **Storage** | S3-compatible (AWS S3, MinIO, GCS) or network filesystem (EFS, NFS) |
| **TLS** | Valid certificates (Let's Encrypt, cert-manager, or purchased) |
| **DNS** | A/AAAA records pointing to load balancer / nginx |

### 2.2 Secrets Management (Critical)

**Never** bake secrets into images. Use runtime injection:

| Secret | Source | Rotation |
|--------|--------|----------|
| `SECRET_KEY` | Vault / GitHub Actions secrets / AWS Secrets Manager | Quarterly |
| `DATABASE_URL` (password) | Vault / Cloud provider secret store | Quarterly |
| `REDIS_URL` (password) | Vault / Cloud provider secret store | Quarterly |
| `CELERY_BROKER_URL` | Same as Redis | With Redis |
| TLS certificates | cert-manager / ACME / manual | Auto (90 days) |

**Example: GitHub Actions → Docker Compose**
```yaml
# .github/workflows/deploy.yml
env:
  SECRET_KEY: ${{ secrets.SECRET_KEY }}
  DATABASE_URL: ${{ secrets.DATABASE_URL }}
  REDIS_URL: ${{ secrets.REDIS_URL }}
```

---

## 3. Environment Configuration

### 3.1 Production `.env` Template

```env
# Application
APP_ENV=production
APP_HOST=127.0.0.1
APP_PORT=8000
SECRET_KEY=<32+ char random, unique per env>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Database (PostgreSQL with SSL)
DATABASE_URL=postgresql://docuflow_user:***@db-host:5432/docuflow_prod?sslmode=require

# Storage (S3-compatible example)
STORAGE_DIR=/app/storage  # Mounted volume
MAX_UPLOAD_SIZE_MB=20

# Redis (with password, TLS in prod)
REDIS_URL=redis://:***@redis-host:6379/0
CELERY_BROKER_URL=redis://:***@redis-host:6379/1
CELERY_RESULT_BACKEND=redis://:***@redis-host:6379/2

# OCR
TESSERACT_CMD=/usr/bin/tesseract

# Optional: S3 storage (if implemented)
# AWS_ACCESS_KEY_ID=***
# AWS_SECRET_ACCESS_KEY=***
# AWS_S3_BUCKET=docuflow-storage
# AWS_S3_REGION=us-east-1
```

### 3.2 Validation Checklist

- [ ] `SECRET_KEY` ≥ 32 chars, cryptographically random, unique per environment
- [ ] `DATABASE_URL` uses strong password, SSL/TLS (`sslmode=require`)
- [ ] `REDIS_URL` has password, TLS if managed service supports
- [ ] `APP_ENV=production`
- [ ] `ACCESS_TOKEN_EXPIRE_MINUTES ≤ 60`
- [ ] `STORAGE_DIR` points to persistent, backed-up volume
- [ ] `.env` file **never** committed (verify `.gitignore`)
- [ ] No secrets in Docker image (use `--build-arg` only for non-secrets)

---

## 4. Docker Deployment

### 4.1 Dockerfile (Production)

```dockerfile
# Dockerfile
FROM python:3.11-slim

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libtesseract-dev \
    poppler-utils \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# App user (non-root)
RUN groupadd -r appuser && useradd -r -g appuser appuser
WORKDIR /app

# Dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY --chown=appuser:appuser . .

# Storage directories
RUN mkdir -p /app/storage/uploads /app/storage/reports \
    && chown -R appuser:appuser /app/storage

USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/health || exit 1

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
```

### 4.2 docker-compose.prod.yml

```yaml
version: '3.8'

services:
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
      - ./static:/app/static:ro
    depends_on:
      - web
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "wget", "-q", "--spider", "http://localhost/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  web:
    build: .
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
    environment:
      - APP_ENV=production
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - CELERY_BROKER_URL=${CELERY_BROKER_URL}
      - CELERY_RESULT_BACKEND=${CELERY_RESULT_BACKEND}
      - SECRET_KEY=${SECRET_KEY}
      - STORAGE_DIR=/app/storage
      - TESSERACT_CMD=/usr/bin/tesseract
    volumes:
      - storage_data:/app/storage
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G

  celery_worker:
    build: .
    command: celery -A app.tasks.celery_app worker --loglevel=info --concurrency=4 --prefetch-multiplier=4
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - CELERY_BROKER_URL=${CELERY_BROKER_URL}
      - CELERY_RESULT_BACKEND=${CELERY_RESULT_BACKEND}
      - STORAGE_DIR=/app/storage
      - TESSERACT_CMD=/usr/bin/tesseract
    volumes:
      - storage_data:/app/storage
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
    restart: unless-stopped
    deploy:
      replicas: 2
      resources:
        limits:
          cpus: '2'
          memory: 4G

  celery_beat:
    build: .
    command: celery -A app.tasks.celery_app beat --loglevel=info --scheduler celery.beat.PersistentScheduler
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - REDIS_URL=${REDIS_URL}
      - CELERY_BROKER_URL=${CELERY_BROKER_URL}
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy
    restart: unless-stopped

  db:
    image: postgres:15-alpine
    environment:
      - POSTGRES_USER=docuflow_user
      - POSTGRES_PASSWORD=${DB_PASSWORD}
      - POSTGRES_DB=docuflow_prod
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U docuflow_user -d docuflow_prod"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 4G

  redis:
    image: redis:7-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD} --appendonly yes --maxmemory 2gb --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "-a", "${REDIS_PASSWORD}", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 2G

volumes:
  postgres_data:
  redis_data:
  storage_data:
```

### 4.3 nginx.conf (Production)

```nginx
events {
    worker_connections 1024;
}

http {
    upstream docuflow_backend {
        least_conn;
        server web:8000 max_fails=3 fail_timeout=30s;
        # Add more web instances for scaling
        # server web2:8000 max_fails=3 fail_timeout=30s;
    }

    # Rate limiting zones
    limit_req_zone $binary_remote_addr zone=login:10m rate=5r/s;
    limit_req_zone $binary_remote_addr zone=api:10m rate=100r/s;
    limit_req_zone $binary_remote_addr zone=upload:10m rate=10r/s;

    # Security headers
    add_header X-Content-Type-Options nosniff always;
    add_header X-Frame-Options DENY always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy strict-origin-when-cross-origin always;
    add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;

    # Hide nginx version
    server_tokens off;

    # Logging
    access_log /var/log/nginx/access.log json;
    error_log /var/log/nginx/error.log warn;

    server {
        listen 80;
        server_name docuflow.example.com;
        return 301 https://$server_name$request_uri;
    }

    server {
        listen 443 ssl http2;
        server_name docuflow.example.com;

        ssl_certificate /etc/nginx/certs/fullchain.pem;
        ssl_certificate_key /etc/nginx/certs/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;
        ssl_ciphers HIGH:!aNULL:!MD5;

        # HSTS
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

        # Static files
        location /static/ {
            alias /app/static/;
            expires 1y;
            add_header Cache-Control "public, immutable";
        }

        # Health check (no rate limit)
        location /api/health {
            proxy_pass http://docuflow_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Login - strict rate limit
        location /api/auth/login {
            limit_req zone=login burst=10 nodelay;
            proxy_pass http://docuflow_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Upload - moderate rate limit
        location /api/documents/upload {
            limit_req zone=upload burst=20 nodelay;
            client_max_body_size 25M;
            proxy_pass http://docuflow_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_read_timeout 300s;
            proxy_send_timeout 300s;
        }

        # General API
        location /api/ {
            limit_req zone=api burst=200 nodelay;
            proxy_pass http://docuflow_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_read_timeout 60s;
        }

        # Frontend routes (Jinja2 templates)
        location / {
            proxy_pass http://docuflow_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
```

---

## 5. Database Migration & Initialization

### 5.1 Alembic Migrations (Production)

```bash
# 1. Ensure DATABASE_URL points to production PostgreSQL
export DATABASE_URL=postgresql://user:***@host:5432/docuflow_prod?sslmode=require

# 2. Run migrations
alembic upgrade head

# 3. Verify
alembic current
```

### 5.2 Initial Data Seeding

```bash
# Run inside web container or separately
python scripts/init_db.py
# Creates admin/manager/viewer accounts
```

### 5.3 PostgreSQL Tuning (Recommended)

```sql
-- In postgresql.conf or via ALTER SYSTEM
shared_buffers = 25% RAM          # e.g., 4GB for 16GB RAM
effective_cache_size = 75% RAM    # e.g., 12GB
maintenance_work_mem = 1GB
work_mem = 64MB
max_connections = 200
random_page_cost = 1.1            # For SSD
effective_io_concurrency = 200    # For SSD
wal_buffers = 64MB
checkpoint_completion_target = 0.9
```

---

## 6. Celery Configuration (Production)

### 6.1 Worker Settings

```python
# app/tasks/celery_app.py additions for production
celery_app.conf.update(
    # Reliability
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=4,
    worker_max_tasks_per_child=1000,
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # Serialization
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    
    # Timezone
    timezone='UTC',
    enable_utc=True,
    
    # Result backend
    result_expires=3600,  # 1 hour
    result_compression='gzip',
    
    # Beat scheduler persistence
    beat_scheduler='celery.beat.PersistentScheduler',
    beat_schedule_filename='/app/storage/celerybeat-schedule',
)
```

### 6.2 Scaling Workers

```bash
# Horizontal scaling: add more worker containers
docker-compose -f docker-compose.prod.yml up -d --scale celery_worker=4

# Monitor queue depth
celery -A app.tasks.celery_app inspect active
celery -A app.tasks.celery_app inspect reserved
```

### 6.3 Flower Monitoring (Optional)

```yaml
# Add to docker-compose.prod.yml
flower:
  image: mher/flower:2.0
  command: celery -A app.tasks.celery_app flower --port=5555 --basic_auth=admin:${FLOWER_PASSWORD}
  ports:
    - "5555:5555"
  environment:
    - CELERY_BROKER_URL=${CELERY_BROKER_URL}
  depends_on:
    - redis
```

Access at `https://docuflow.example.com/flower` (via nginx proxy)

---

## 7. Storage Configuration

### 7.1 Local Volume (Single Host)

```yaml
volumes:
  storage_data:
    driver: local
    driver_opts:
      type: none
      o: bind
      device: /mnt/docuflow-storage
```

### 7.2 S3/MinIO (Multi-Host / Cloud)

**Option A: Mount via s3fs/fuse (simple)**
```yaml
# In web and celery_worker services
volumes:
  - type: bind
    source: /mnt/s3-mount
    target: /app/storage
```
Run `s3fs docuflow-bucket /mnt/s3-mount -o passwd_file=~/.passwd-s3fs,url=https://s3.amazonaws.com`

**Option B: Application-level S3 (recommended for scale)**
- Modify `document_service.save_uploaded_file()` and `report_generators` to use `boto3`
- Set `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` env vars

---

## 8. SSL/TLS Certificates

### 8.1 Let's Encrypt (certbot)

```bash
# On nginx host
sudo certbot --nginx -d docuflow.example.com -d www.docuflow.example.com

# Auto-renewal
sudo systemctl enable certbot.timer
```

### 8.2 cert-manager (Kubernetes)

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: docuflow-tls
  namespace: docuflow
spec:
  secretName: docuflow-tls-secret
  issuerRef:
    name: letsencrypt-prod
    kind: ClusterIssuer
  dnsNames:
    - docuflow.example.com
```

---

## 9. Monitoring & Observability

### 9.1 Health Checks

| Endpoint | Purpose |
|----------|---------|
| `GET /api/health` | Liveness/readiness for nginx, k8s |
| `GET /api/health/db` | Database connectivity (add if needed) |
| `GET /api/health/redis` | Redis connectivity (add if needed) |

### 9.2 Logging

```python
# Add to app/main.py or config.py
import logging
import json

class JSONFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        })

# Configure in production
logging.basicConfig(
    level=logging.INFO,
    handlers=[logging.StreamHandler()],  # stdout for container logs
    format='%(message)s'
)
```

### 9.3 Metrics (Prometheus)

```python
# Add prometheus-fastapi-instrumentator
from prometheus_fastapi_instrumentator import Instrumentator

Instrumentator().instrument(app).expose(app, endpoint="/metrics")
```

Scrape via Prometheus, visualize in Grafana.

---

## 10. Backup & Disaster Recovery

### 10.1 Database Backup

```bash
# Daily automated backup (cron)
pg_dump -h $DB_HOST -U docuflow_user -d docuflow_prod \
  --no-owner --no-privileges --format=custom \
  > /backups/docuflow_$(date +%F).dump

# Retain 30 days
find /backups -name "docuflow_*.dump" -mtime +30 -delete
```

### 10.2 Storage Backup

```bash
# If local volume
rsync -av /mnt/docuflow-storage/ /backups/storage/

# If S3
aws s3 sync s3://docuflow-bucket/ s3://docuflow-backup-bucket/ --storage-class GLACIER
```

### 10.3 Recovery Procedure

1. Restore PostgreSQL: `pg_restore -d docuflow_prod /backups/docuflow_2026-11-29.dump`
2. Restore storage volume/S3 bucket
3. Verify `alembic current` matches
4. Restart services

---

## 11. CI/CD Pipeline (GitHub Actions Example)

```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install -r requirements.txt
      - run: pytest tests/ -v

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/build-push-action@v5
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}/docuflow:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
      - name: Deploy via SSH
        run: |
          ssh ${{ secrets.SSH_USER }}@${{ secrets.SSH_HOST }} '
            cd /opt/docuflow &&
            docker compose -f docker-compose.prod.yml pull &&
            docker compose -f docker-compose.prod.yml up -d --remove-orphans
          '
        env:
          SECRET_KEY: ${{ secrets.SECRET_KEY }}
          DATABASE_URL: ${{ secrets.DATABASE_URL }}
          REDIS_URL: ${{ secrets.REDIS_URL }}
          REDIS_PASSWORD: ${{ secrets.REDIS_PASSWORD }}
          DB_PASSWORD: ${{ secrets.DB_PASSWORD }}
```

---

## 12. Rollback Procedure

```bash
# 1. Previous image tag
PREV_TAG=ghcr.io/user/docuflow:abc1234

# 2. Update docker-compose or k8s deployment
docker-compose -f docker-compose.prod.yml pull
docker tag $PREV_TAG ghcr.io/user/docuflow:latest

# 3. Rolling restart
docker-compose -f docker-compose.prod.yml up -d --no-deps web celery_worker

# 4. Verify health
curl -f https://docuflow.example.com/api/health

# 5. If DB migration ran, manual rollback may be needed:
alembic downgrade -1  # Only if migration is reversible
```

---

## 13. Security Hardening Checklist (Deployment)

- [ ] nginx rate limiting enabled
- [ ] TLS 1.2+ only, strong ciphers
- [ ] HSTS header with preload
- [ ] Redis password + TLS
- [ ] PostgreSQL SSL required
- [ ] Non-root containers (Dockerfile USER)
- [ ] Read-only root filesystem (where possible)
- [ ] Drop ALL capabilities, add only needed
- [ ] Secrets injected at runtime, not in image
- [ ] `.env` not in image, not in repo
- [ ] Security scanning: `trivy image`, `docker scout`
- [ ] Dependency scanning: `pip-audit` in CI
- [ ] Container image signing (cosign/sigstore)

---

## 14. Cost Optimization Notes

| Service | Optimization |
|---------|--------------|
| **Web** | Spot instances for workers, scale to zero at night (if batch-only) |
| **Celery** | Scale workers based on queue depth (KEDA / custom) |
| **Database** | Read replicas for analytics queries, connection pooling (PgBouncer) |
| **Redis** | Separate instances for broker vs cache vs results |
| **Storage** | Lifecycle policies: move old reports to Glacier/Archive |

---

## 15. Troubleshooting Deployment Issues

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| `502 Bad Gateway` | Web container not healthy | Check `docker logs web`, verify DB/Redis connectivity |
| `Celery tasks stuck` | Redis connection / broker down | `docker logs redis`, check `REDIS_URL` password |
| `DB migration fails` | Schema conflict | `alembic history`, manual resolution, backup first |
| `File upload fails` | Storage volume permissions | `chown -R appuser:appuser /app/storage` |
| `OCR not working` | Tesseract missing in container | Verify `tesseract-ocr` in Dockerfile, `TESSERACT_CMD` path |
| `High memory (Celery)` | `worker_max_tasks_per_child` too high | Set to 100-500, monitor memory growth |

---

*This guide covers Docker Compose deployment. For Kubernetes, adapt services to Deployments, Services, ConfigMaps, Secrets, and Ingress. Core configuration principles remain identical.*

---

**Last Updated:** 2026-11-29  
**Version:** 1.0  
**Next Review:** Before production launch