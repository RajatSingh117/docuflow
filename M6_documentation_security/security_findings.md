# DocuFlow — Security Findings & Recommendations

> **Security review based on codebase inspection (app/, config, dependencies) and test execution**
> **Review Date:** 2026-11-29
> **Reviewer:** M6 — Documentation & Security

---

## Executive Summary

| Metric | Count |
|--------|-------|
| Critical | 0 |
| High | 2 |
| Medium | 5 |
| Low | 4 |
| Informational | 3 |

**Overall Assessment:** DocuFlow implements strong security fundamentals (RBAC, input validation, path traversal protection, audit logging). Several improvements are recommended for production hardening, particularly around token management, rate limiting, and OCR dependency security.

---

## Findings

### HIGH Severity

#### SEC-H01: No Refresh Token Mechanism — Long-Lived Access Tokens
| Detail | Value |
|--------|-------|
| **Component** | `app/services/auth_service.py`, `app/api/auth.py` |
| **Current Behavior** | JWT access tokens expire in `ACCESS_TOKEN_EXPIRE_MINUTES` (default 1440 = 24 hours). No refresh token flow exists. |
| **Risk** | Token theft grants 24h access. No way to revoke sessions without changing `SECRET_KEY` (invalidates all users). Password change doesn't invalidate existing tokens. |
| **Evidence** | `create_access_token()` only creates access token. `login()` returns access token + sets cookie. No refresh token storage, rotation, or revocation list. |
| **Reproduction** | 1. Login as user → capture JWT. 2. Change password (if implemented). 3. Original JWT still works until expiry. |
| **Recommendation** | Implement refresh token flow: short-lived access tokens (15-30 min), rotating refresh tokens stored in DB with revocation list. Add token revocation on password change/logout-all-devices. |
| **Effort** | Medium (new DB table, auth endpoints, middleware) |

#### SEC-H02: Default SECRET_KEY in Codebase
| Detail | Value |
|--------|-------|
| **Component** | `app/config.py` line 11 |
| **Current Behavior** | `SECRET_KEY: str = "docuflow-secret-key-development-mode-secure-2026"` hardcoded as default |
| **Risk** | If `.env` not configured (or committed), production uses known key → JWT forgery, session hijacking |
| **Evidence** | `Settings.SECRET_KEY` has insecure default. `.env.example` warns but doesn't enforce. |
| **Reproduction** | Deploy without `.env` → app starts with default key → attacker can forge valid JWTs |
| **Recommendation** | 1. Remove default; make `SECRET_KEY` required (raise on missing). 2. Add startup validation: reject keys < 32 chars or matching known defaults. 3. CI check: fail if `.env` contains default key. |
| **Effort** | Low (config change + validation) |

---

### MEDIUM Severity

#### SEC-M01: No Rate Limiting on Authentication Endpoints
| Detail | Value |
|--------|-------|
| **Component** | `app/api/auth.py` — `/login`, `/register` |
| **Current Behavior** | Unlimited login attempts. No IP-based or account-based throttling. |
| **Risk** | Credential stuffing, brute-force attacks, account enumeration via timing |
| **Evidence** | No `slowapi` / `fastapi-limiter` integration. No failed attempt tracking in `AuditLog` with rate logic. |
| **Reproduction** | `for i in {1..100}; do curl -X POST /api/auth/login -d '{"email":"x","password":"y"}'; done` — all return 401, no lockout |
| **Recommendation** | Add `slowapi` with Redis backend: 5 req/min per IP on `/login`, 10 req/min on `/register`. Track failed attempts per email; lockout after 5 failures for 15 min. |
| **Effort** | Low-Medium |

#### SEC-M02: Redis Unauthenticated in Default Configuration
| Detail | Value |
|--------|-------|
| **Component** | `docker-compose.yml`, `.env.example` |
| **Current Behavior** | Redis runs without password (`redis://localhost:6379/0`). Celery broker/result backend exposed. |
| **Risk** | Unauthorized queue access, task injection, result theft, DoS via queue flooding |
| **Evidence** | `docker-compose.yml` Redis service has no `command: redis-server --requirepass`. `.env.example` shows no password. |
| **Recommendation** | 1. Production: `REDIS_URL=redis://:***@host:6379/0`. 2. `redis.conf` with `requirepass` + `tls-port`. 3. Celery `broker_use_ssl` / `redis_backend_use_ssl`. 4. Network isolation (Redis not publicly exposed). |
| **Effort** | Low (config) to Medium (TLS certs) |

#### SEC-M03: No Content Security Policy Nonce/Hash for Inline Scripts
| Detail | Value |
|--------|-------|
| **Component** | `app/main.py` CSP header, `app/templates/base.html` |
| **Current Behavior** | CSP: `script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net` |
| **Risk** | `'unsafe-inline'` defeats XSS protection for inline scripts. Template uses inline event handlers (`onclick="handleLogout()"`). |
| **Evidence** | `base.html` line 93: `onclick="handleLogout()"` requires `'unsafe-inline'`. Chart.js loaded from CDN. |
| **Recommendation** | 1. Move all JS to static files. 2. Use CSP nonces: generate per-request nonce, pass to template, `script-src 'nonce-{value}'`. 3. Remove `'unsafe-inline'`. 4. Consider self-hosting Chart.js. |
| **Effort** | Medium (refactor templates + middleware) |

#### SEC-M04: Tesseract OCR Binary Execution — Potential Command Injection
| Detail | Value |
|--------|-------|
| **Component** | `app/processors/image_processor.py` line 10, `app/config.py` line 22 |
| **Current Behavior** | `pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD` — user-controllable via `.env` |
| **Risk** | If attacker controls `.env` (or env var injection), arbitrary command execution via `TESSERACT_CMD=rm -rf /` |
| **Evidence** | `TESSERACT_CMD` passed directly to `pytesseract` which uses `subprocess.run()`. No validation of path. |
| **Reproduction** | Set `TESSERACT_CMD=/bin/sh -c 'id > /tmp/pwned'` → trigger OCR → command executes as app user |
| **Recommendation** | 1. Validate `TESSERACT_CMD` is absolute path to existing executable. 2. Allowlist: only `/usr/bin/tesseract`, `/usr/local/bin/tesseract`, `/opt/homebrew/bin/tesseract`. 3. Run OCR in isolated container/sandbox (future). |
| **Effort** | Low (validation) |

#### SEC-M05: No Security Headers for HSTS / Permissions-Policy
| Detail | Value |
|--------|-------|
| **Component** | `app/main.py` security middleware |
| **Current Behavior** | Sets: X-Content-Type-Options, X-Frame-Options, X-XSS-Protection, Referrer-Policy, CSP. Missing: HSTS, Permissions-Policy, Cross-Origin-Opener-Policy, Cross-Origin-Resource-Policy. |
| **Risk** | Downgrade attacks (no HSTS), feature policy uncontrolled, cross-origin leaks |
| **Recommendation** | Add to middleware:
```
Strict-Transport-Security: max-age=31536000; includeSubDomains (prod only)
Permissions-Policy: geolocation=(), microphone=(), camera=()
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Resource-Policy: same-origin
``` |
| **Effort** | Low |

---

### LOW Severity

#### SEC-L01: Password Change Doesn't Invalidate Existing Sessions
| Detail | Value |
|--------|-------|
| **Component** | `app/api/users.py` (if implemented), `auth_service.py` |
| **Current Behavior** | No password change endpoint visible. If added, JWTs remain valid until expiry. |
| **Risk** | Compromised password → attacker retains access via valid JWT |
| **Recommendation** | On password change: add `token_version` to User model, include in JWT payload, validate on each request. Increment version on password change → all old tokens invalid. |
| **Effort** | Low-Medium |

#### SEC-L02: Audit Log IP Address Trusts Proxy Headers
| Detail | Value |
|--------|-------|
| **Component** | `app/api/deps.py` `get_token_from_request`, various audit log calls |
| **Current Behavior** | `request.client.host` used directly. Behind nginx, this returns nginx container IP, not real client. |
| **Risk** | Audit logs show incorrect IPs; IP-based rate limiting bypassable |
| **Recommendation** | Use `X-Forwarded-For` / `X-Real-IP` with trusted proxy configuration. FastAPI `ProxyHeadersMiddleware` or manual parsing with known proxy CIDR. |
| **Effort** | Low |

#### SEC-L03: File Type Validation Relies on Extension + Magic Bytes Only
| Detail | Value |
|--------|-------|
| **Component** | `app/services/document_service.py` `validate_file_content()` |
| **Current Behavior** | Checks magic bytes for PDF, PNG, JPEG, TIFF, XLSX. CSV only checks UTF-8 decodability. |
| **Risk** | Polyglot files (valid PDF + valid ZIP) could bypass. CSV with malicious formulas (=cmd|'/c calc'!A0) not detected. |
| **Evidence** | CSV validation: `content[:4096].decode("utf-8")` — no formula/command detection. |
| **Recommendation** | 1. Use `python-magic` / `filetype` library for MIME detection. 2. For CSV: reject cells starting with `=`, `+`, `-`, `@`. 3. Consider ClamAV scan for uploads (future). |
| **Effort** | Low-Medium |

#### SEC-L04: Error Messages May Leak Internal Details in Development
| Detail | Value |
|--------|-------|
| **Component** | `app/main.py` exception handlers, `app/api/*` HTTPException details |
| **Current Behavior** | `APP_ENV=development` shows full tracebacks. Some HTTPException messages include internal details (e.g., "Invalid storage path traversal"). |
| **Risk** | Information disclosure in non-production environments |
| **Recommendation** | Ensure `APP_ENV=production` removes tracebacks. Generic error messages in prod: "Internal server error" + log correlation ID. |
| **Effort** | Low |

---

### INFORMATIONAL

#### SEC-I01: Consider Implementing API Versioning
| Detail | Value |
|--------|-------|
| **Current** | No version prefix (`/api/...`) |
| **Recommendation** | Add `/api/v1/` prefix for future compatibility. Use `APIRouter(prefix="/api/v1")`. |

#### SEC-I02: Add Security.txt / Well-Known Endpoint
| Detail | Value |
|--------|-------|
| **Recommendation** | `/.well-known/security.txt` with contact, policy, encryption keys for vulnerability reporting. |

#### SEC-I03: Dependency Scanning Not Configured
| Detail | Value |
|--------|-------|
| **Recommendation** | Add `pip-audit` or `safety` to CI. Pin dependencies in `requirements.txt` (currently unpinned minimums). Consider `pip-tools` for lock files. |

---

## Verified Security Controls (Working as Designed)

| Control | Implementation | Verified |
|---------|----------------|----------|
| Password hashing | bcrypt (cost=12) via PBKDF2-HMAC-SHA256 | ✅ |
| JWT authentication | HS256, sub=user.id, exp validation | ✅ |
| RBAC enforcement | `require_role()` dependency on all protected routes | ✅ |
| File extension allowlist | 7 types only | ✅ |
| Magic byte validation | PDF, PNG, JPEG, TIFF, XLSX signatures | ✅ |
| File size limit | FastAPI `File(max_size=...)` + config | ✅ |
| Randomized filenames | `uuid4().hex + ext` | ✅ |
| Path traversal protection | `Path.resolve()` + `STORAGE_DIR` boundary check | ✅ |
| SQL injection prevention | SQLAlchemy ORM (parameterized) | ✅ |
| XSS prevention (template) | Jinja2 autoescape enabled by default | ✅ |
| Security headers middleware | CSP, X-Frame, X-Content-Type, Referrer-Policy | ✅ |
| Audit logging | `AuditLog` table on all sensitive actions | ✅ |
| Processing logs | `ProcessingLog` per job with levels | ✅ |
| No secrets in logs | Verified: no `SECRET_KEY`, passwords, tokens logged | ✅ |
| Duplicate job prevention | SHA-256 + active job status check | ✅ |
| HttpOnly cookie | `httponly=True, samesite=lax` | ✅ |

---

## Recommended Prioritization

| Priority | Findings | Target |
|----------|----------|--------|
| **P0 (Pre-Production)** | SEC-H02 (default SECRET_KEY), SEC-M02 (Redis auth), SEC-M01 (rate limiting) | Before any production deploy |
| **P1 (First Release)** | SEC-H01 (refresh tokens), SEC-M03 (CSP nonce), SEC-M04 (Tesseract validation) | v1.1 |
| **P2 (Hardening)** | SEC-L01 (token version), SEC-L02 (proxy IPs), SEC-L03 (CSV formulas), SEC-L04 (error sanitization) | v1.2 |
| **P3 (Continuous)** | SEC-I01, SEC-I02, SEC-I03 | Ongoing |

---

## Testing Performed

See `security_test_results.md` for executed test cases:
- SEC-01: Unauthenticated API access → PASS
- SEC-02: Viewer upload attempt → PASS
- SEC-03: Path traversal → PASS
- SEC-04: SQL injection in search → PASS
- Additional manual tests: JWT tampering, role escalation, file type bypass attempts

---

## Disclaimer

> This review covers codebase inspection and targeted testing. It is **not** a full penetration test. Production deployments should undergo independent security assessment. No warranty of completeness or absolute security is implied.

---

*Findings based on DocuFlow commit `main` as of 2026-11-29. Update on significant changes.*