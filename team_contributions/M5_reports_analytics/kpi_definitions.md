# KPI Definitions

Observed on the DocuFlow dashboard (2026-11-28) with 5 synthetic documents.
"Existing" = visible in the app. "Proposed" = my suggestion, not in the app.
Data sources must be confirmed in app/services/analytics_service.py.

| # | KPI | Formula | Purpose | Data source | Status |
|---|---|---|---|---|---|
| 1 | Total Documents Uploaded | Count of all stored documents | Shows upload volume | Documents table | Existing (dashboard "Total Documents") |
| 2 | Total Documents Processed | Successful + Failed jobs | Shows completed work | Processing jobs (status) | Proposed as a separate card |
| 3 | Success Rate | Successful / (Successful + Failed) x 100 | Shows pipeline reliability | Processing jobs (status) | Existing ("completion rate") |
| 4 | Failure Rate | Failed / (Successful + Failed) x 100 | Shows error level | Processing jobs (status) | Existing ("failure rate") |
| 5 | Avg Processing Time | Sum of durations of approved jobs / count of approved jobs | Shows speed | Processing jobs (duration) | Existing |
| 6 | Documents by Type | Count of documents grouped by format (PDF, CSV, XLSX, image) | Shows workload mix | Documents table (format) | Proposed (check charts) |
| 7 | Documents Over Time | Count of documents grouped by upload date | Shows volume trend | Documents table (created date) | Proposed (check charts) |
| 8 | Pending Document Count | Jobs in progress/queued + Awaiting review | Shows backlog | Processing jobs (status) | Existing (two cards) |
| 9 | Validation Failure Count | Count of records with invalid/missing status | Shows data quality | Validation results | Proposed |
| 10 | Review / Approval Stats | Approved records / total records; avg review time | Shows human review load | Records, reviews | Partly existing ("Awaiting Review") |

## Notes on existing calculations (observed)
- Success rate excludes NEEDS_REVIEW jobs from the denominator.
- Avg processing time counts approved jobs only.
- Sample size at observation: 5 documents, so rates are indicative only.