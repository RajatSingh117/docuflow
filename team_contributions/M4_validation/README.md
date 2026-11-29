# M4 – Data Validation & Business Rules

**Owner:** M4 · **Branch:** `feature/m4-validation_audit` · **Baseline:** `main` @ `d4ef25d`

## Purpose
Evaluate whether DocuFlow's validation system correctly judges extracted document data as accurate, complete and logically consistent. This folder documents the validation rules that **already exist**, the checks the PRD requires but the code lacks, and **proposed** new rules – kept clearly separate – together with actual test results from running the existing implementation.

**No file in `app/` was modified.** All test data is synthetic.

## What was evaluated
- `app/validators/engine.py` – `ValidationEngine` (required fields, formats, consistency, duplicates)
- `app/extractors/normalizers.py` – amount/date/currency/phone normalisation that runs *before* validation
- `app/services/processing_service.py` and `review_service.py` – how validation results are stored per record and per field, re-run on edit, and approved
- `app/api/documents.py` – document-level duplicate (SHA-256) check
- Input paths tested: CSV, Excel, PDF (repo samples and synthetic), review-screen edits, bulk approval

## Contents

| File | Purpose |
|---|---|
| `README.md` | This overview |
| `validation_rules.md` | All rules in three separate parts: **existing**, **PRD-required but missing**, **proposed** – each with ID, field, condition, valid/invalid example, expected vs actual behaviour and status |
| `validation_test_cases.xlsx` | 126 valid/invalid/boundary scenarios with expected and actual results, live summary formulas, findings sheet |
| `validation_results.md` | Results of testing the existing system, prioritised findings (F-01 to F-15), what works well, limits |
| `edge_cases.md` | Unusual inputs and boundary conditions, with results and open questions |
| `business_rules.md` | Proposed business rules (BR-01 to BR-14) and the decisions needed from the business owner |
| `improvement_suggestions.md` | Prioritised recommendations with reasoning, verified in a scratch copy |
| `validation_report.md` | Validation Detection Rate report (PRD 8.4) |
| `duplicate_detection_tests.md` | Duplicate detection log (document level and record level) |
| `proposed_fixes.patch` | **Not applied.** Suggested code changes for the lead's review (see below) |
| `sample_invalid_data/` | Two synthetic CSV files to upload through the web UI for manual testing and screenshots, with the results the pipeline gives |
| `scripts/` | `m4_validation_probe.py` (test harness), `build_test_cases_xlsx.py`, `build_results_md.py`, `build_reports.py`, `findings.py` |
| `ui_verification.md` | What the real web app shows for the sample invalid file, compared with the script results, plus remaining UI checks |

## Headline results
- **126 test cases:** 67 pass · 5 partial · 42 fail (existing or PRD-required behaviour) · 12 gaps (proposed rules not implemented).
- **Validation detection rate:** 62.1 % of known-invalid values flagged (54.5 % strict); 3 false positives. The test set was built to find gaps, so this describes the test set, not real-world accuracy.
- **Works well:** missing mandatory fields (engine level), negative/zero totals, tax above total, due date before invoice date, gross email errors, record status precedence, duplicate-file upload (409), review-edit re-validation.
- **Main problems:** blank CSV/Excel cells become the text `nan` and are accepted; accounting negatives `(50.00)` become positive; impossible dates such as `2026-02-30` pass; a duplicate invoice number on the row directly above (same file) is missed; "Approve All Records" approves INVALID records; PDF extraction can return wrong but well-formed values (invoice number `Acme`, the Subtotal as the total) that validation accepts, which is why the dashboard shows 100 % "extraction accuracy".

## About `proposed_fixes.patch`
The team lead asked that `app/` not be changed without approval, so the fixes are provided **only as a patch file**. In a scratch copy of the repository (not the real one) they raised passing cases from 67 to 103 of 126, and the repo's own 86 tests still passed. Details and caveats: `improvement_suggestions.md`.

## How to reproduce
```bash
# repository root, virtualenv active, `pip install -r requirements.txt` done
python team_contributions/M4_validation/scripts/m4_validation_probe.py --json results.json
python team_contributions/M4_validation/scripts/build_test_cases_xlsx.py results.json team_contributions/M4_validation/validation_test_cases.xlsx
python team_contributions/M4_validation/scripts/build_results_md.py results.json team_contributions/M4_validation/validation_results.md
python team_contributions/M4_validation/scripts/build_reports.py results.json team_contributions/M4_validation
```
The harness uses a temporary SQLite database and storage folder; the application database and `storage/` are never touched.

## Limitations
 Results for blank cells depend on the pandas version (this run: 3.1.1), so re-run the script on your machine and compare.
