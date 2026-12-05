# Test Plan – DocuFlow M2

## Objective
Verify authentication, RBAC, document ingestion, processing, extraction, validation, review/approval, reporting, and error handling.

## Scope
1. Registration, login, authentication, and roles (Admin, Processing Manager, Viewer).
2. PDF, image, CSV, and Excel uploads.
3. File type, size, empty/corrupt, and duplicate checks.
4. Digital PDF extraction and OCR.
5. Validation rules and error handling.
6. Review, manual correction, and approval.
7. PDF/Excel report generation and download.
8. Background and scheduled processing.
9. Unauthorized access and permissions.

## Environment
Windows; Python 3.13.14; SQLite; FastAPI/Uvicorn; pytest; local branch `feature/m2-testing`.

## Approach
- Run focused automated tests and record exact output.
- Attempt full repository test collection and record blockers.
- Exercise role logins and navigation.
- Upload supported sample documents and compare extraction with source.
- Exercise validation, correction, and approval.
- Exercise negative and boundary cases, direct API permissions, reports, and scheduling.
- Record actual results and evidence. Never mark unexecuted tests as passed.

## Test data
Use synthetic/public PDFs, images, CSVs, and XLSX files, including valid, invalid, duplicate, empty, and boundary-size samples. Do not use personal documents in shared evidence.

## Entry criteria
Repository and feature branch ready; dependencies installed; database configured; application starts; safe test accounts/files available.

## Exit criteria
Each scenario has an honest status; defects have reproduction steps; unexecuted cases remain NOT RUN; artifacts are committed under `team_contributions/M2_testing/` and reviewed.

## Risks
Full-suite collection has an M3 import blocker in this environment. Manual verification is incomplete for some formats and workflows. No application source code was modified by M2.
