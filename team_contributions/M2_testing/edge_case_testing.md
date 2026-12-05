# Edge-Case Testing – DocuFlow M2

## Automated repository coverage
`pytest tests/ -v` passed 86 tests. Existing tests include empty/corrupt/unsupported/spoofed files, security headers, missing downloads, validation, duplicate handling, path traversal, timezone/migrations, authentication/RBAC, processing, reports, reviews, schedules, and processors. These are repository automated tests, not separate manual UI tests for every case.

## Manually exercised
| Scenario | Result | Notes |
|---|---|---|
| Non-invoice offer letter with invoice-only required fields absent | ISSUE OBSERVED | Record remained `MISSING` |
| Correct visible fields then approve | BLOCKED | Approval refused while record status was `MISSING` |
| Compare offer-letter extraction to source | ISSUE OBSERVED | Some company/date values inaccurate |

## Not manually executed – mark NOT RUN
- Empty file upload through UI/API.
- Corrupt PDF upload through UI/API.
- Unsupported extension and MIME/magic-byte mismatch.
- File above configured size limit.
- Duplicate upload through UI/API.
- PNG/JPG/TIFF OCR.
- CSV/XLSX upload and field validation.
- Direct API authorization with Viewer credentials.
- PDF/Excel report generation and downloads.
- Scheduled processing and Celery worker execution.
- Concurrent uploads and large-document performance.
- Bulk approval in isolated test database.

## Safety
Use synthetic/public files and a disposable test database for destructive/bulk actions. Never commit `.env`, databases, credentials, personal documents, or screenshots containing personal data.
