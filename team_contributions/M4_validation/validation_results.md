# Validation Results – Existing DocuFlow Validation System (M4)

**Baseline tested:** repository commit `d4ef25d` (`main`), unmodified. No file under `app/` was changed.
**Method:** `scripts/m4_validation_probe.py` runs 126 synthetic test cases through seven paths (table below). It uses a throw-away SQLite database and storage folder, so the application database is never touched. The same results, with filters and live summary formulas, are in `validation_test_cases.xlsx`.
**Environment of this run:** Python 3.12.3, pandas 3.1.1. CSV/XLSX blank-cell results depend on the pandas version: **re-run the script on your own machine and compare** (`pip show pandas`; `requirements.txt` only pins `pandas>=2.2.0`).
**Existing repository tests** (`tests/unit/test_validation_engine.py`, `tests/edge_cases`) were also run: 22 passed. They cover the "happy" validation paths and upload basics (empty, corrupt, spoofed files), which is why the gaps below were not caught earlier.

## 1. Summary

**126 cases: 67 PASS · 5 PARTIAL · 42 FAIL · 12 GAP**

| Result | Meaning |
|---|---|
| PASS | Actual behaviour matches the expectation |
| PARTIAL | The problem was flagged, but under the wrong category or for the wrong reason |
| FAIL | An existing rule or a PRD-required check does not behave as expected |
| GAP | Only a *proposed* rule (not implemented) would catch this – see `validation_rules.md` Part 3 |

| Group | What it exercises | PASS | PARTIAL | FAIL | GAP | Total |
|---|---|---|---|---|---|---|
| A-Engine | ValidationEngine called directly (rules, boundaries, precedence) | 35 | 0 | 16 | 8 | 59 |
| B-Normalizer | normalize_amount / normalize_date / normalize_currency / normalize_phone | 10 | 0 | 6 | 1 | 17 |
| C-CSV | CSV files through the real pipeline | 4 | 3 | 6 | 1 | 14 |
| D-Excel | XLSX files through the real pipeline | 4 | 1 | 4 | 1 | 10 |
| E-PDF | Repo sample PDFs + synthetic PDFs | 7 | 1 | 7 | 0 | 15 |
| G-Review | Review-screen edits and approvals | 4 | 0 | 3 | 1 | 8 |
| U-Upload API | Document-level SHA-256 duplicate upload (HTTP) | 3 | 0 | 0 | 0 | 3 |

### Validation Detection Rate (PRD section 8.4)
Formula: Correctly detected invalid values ÷ Known invalid values × 100.

- Known invalid values in this test set (existing + PRD-required behaviour): **66**
- Detected correctly (PASS): **36** → strict rate **54.5 %**
- Detected but under the wrong category (PARTIAL): **5** → rate counting PARTIAL as detected **62.1 %**
- Existing rules only (leaving out the PRD-required checks that do not exist yet): **68.3 %** (41 of 60)
- **False positives** (valid input wrongly flagged): **3** (A-48, C-07, C-09) – blank optional tax cell (C-07), whitespace-only optional tax (A-48), day-first dates read month-first (C-09)

**Important caution:** this test set was deliberately built to probe tricky inputs and find gaps. These rates describe *this test set*, not the share of all real-world errors DocuFlow catches. For a fair accuracy figure a random sample of real documents with known errors would be needed.

| Category | Known invalid | Detected (PASS) | Detected, wrong category (PARTIAL) | Rate (PASS+PARTIAL) |
|---|---|---|---|---|
| Amounts and currency | 16 | 13 | 1 | 88% |
| Dates | 10 | 4 | 0 | 40% |
| Duplicates | 8 | 4 | 0 | 50% |
| Email / phone / invoice-number format | 13 | 4 | 0 | 31% |
| Required fields | 12 | 6 | 4 | 83% |
| Review and approval | 4 | 2 | 0 | 50% |
| Status aggregation | 3 | 3 | 0 | 100% |

### What works well
- Missing mandatory fields are detected by the engine (A-01 to A-04) and a document with no extractable text is reported MISSING (E-18).
- Negative and zero totals, tax above total, due date before invoice date and grossly malformed emails are flagged on the paths where they were tested: the engine directly (A-24, A-30, A-31, A-36, A-10 to A-12), XLSX (D-04, D-05, D-10) and PDF (E-14, E-16, E-17). A negative total printed on a PDF is the exception (E-13, F-15).
- Record status precedence INVALID > MISSING > WARNING works as designed (A-60 to A-62).
- Boundaries behave sensibly: total 0.01, tax 0, leap day 2024-02-29, due date equal to invoice date, padded values, upper-case and plus-tagged emails (A-17 to A-19, A-25, A-27, A-39, A-45, A-46, A-47, A-49, A-56). One boundary fails: a whitespace-only optional tax value is flagged INVALID (A-48).
- Duplicate documents (same bytes) are rejected with HTTP 409 and a message naming the original file (U-02); an identical invoice number in a second file is flagged (C-02), as is one separated by at least one row inside the same file (C-14) or created by a review edit (G-07).
- Review-screen edits re-run validation and update the record status (G-01, G-02, G-07); approving a single INVALID record is blocked (G-05).

## 2. Findings (priority order)

| ID | Severity | Finding | Evidence (test IDs) |
|---|---|---|---|
| F-01 | **High** | **Blank cells in CSV/XLSX are stored as the text 'nan'.** A blank invoice_number is accepted as VALID with the value 'nan'; later blank invoice numbers then collide as 'duplicates' of 'nan'. A blank total_amount is reported as 'cannot be parsed' instead of MISSING, a blank invoice_date as a format WARNING, and a blank OPTIONAL tax_amount is wrongly flagged INVALID. | C-05, C-06, C-07, C-11, C-13, D-02, D-03, A-48 |
| F-02 | **High** | **Amount normalizer misreads some values.** normalize_amount('(50.00)') returns +50.0 (accounting negative loses its sign), '1e5' returns 15.0 and '5,5,5' returns 555.0. A negative total written in brackets therefore passes as a valid positive amount. | A-37, B-03, B-04, B-05 |
| F-03 | **High** | **Impossible calendar dates pass validation.** 2026-02-30, 2026-02-29 and 2026-13-45 are accepted because only the digit pattern is checked (CSV, XLSX, PDF and the review screen). The due-vs-invoice comparison is silently skipped when a date cannot be parsed. | A-22, A-23, A-26, A-28, B-10, D-08, E-15, G-03 |
| F-04 | **High** | **Duplicate detection misses consecutive rows and case variants.** An identical invoice number in a second file is flagged (works), and so is a duplicate that is two or more rows away in the same file (C-14). A duplicate on the IMMEDIATELY PRECEDING row is missed in a CSV (C-03), in an XLSX sheet (D-06) and across consecutive sheets (D-07), and so is a duplicate that differs only by letter case (C-04). Cause confirmed by a scratch experiment: app/database.py creates sessions with autoflush=False and the processor flushes a row's fields only when the next row is saved, which happens after that next row has been validated; with autoflush=True the consecutive duplicate is flagged WARNING. | C-03, C-04, D-06, D-07 (passing for contrast: C-02, C-14, G-07) |
| F-12 | **High** | **Wrong but well-formed values are accepted as VALID.** Sample PDF 1 is extracted with invoice_number 'Acme' (real: INV-2026-0042) and total 7550.00 (the Subtotal; real total 8,305.00); sample PDF 2 gives invoice_number 'Global'. All are VALID, because validation checks form, not truth. The three NEEDS_REVIEW sample jobs hold 8 + 21 + 14 = 43 fields, matching the '43 valid of 43 / 100 % extraction accuracy' on the Analytics page: that KPI is a validation pass rate, not true accuracy. | E-01, E-02, E-03, E-05, E-11, E-12, A-59 |
| F-13 | **High** | **Bulk 'Approve All Records' bypasses the validation guard.** approve_record() blocks INVALID/MISSING records unless force_override is set, but approve_job_records() (the 'Approve All Records & Complete Job' button) approves every record in the job with no status check, although its docstring says 'approve all valid records'. | G-06 (passing for contrast: G-05) |
| F-05 | **Medium** | **Field-level validation state is unreliable.** processing_service.py stores the FIRST outcome for a field (variable named worst_status), so a due_date with an INVALID consistency result is stored as VALID. After a review edit only the edited field's state is refreshed, leaving other fields stale. Analytics 'Extraction accuracy' and 'Validation Field Health' are computed from these stored field states. | C-10, G-04 |
| F-06 | **Medium** | **PRD-required checks are missing.** The PRD (section 3.6) requires phone, invoice-number format and currency validation. None exist: 'abc' phone, 'N/A', a 5000-character number, a script tag or SQL text as invoice number, and currency 'XYZ' are all VALID; normalize_currency silently turns any unknown or blank currency into USD, and normalize_phone keeps 'abc' as a phone value and prepends '+1' to 10-digit numbers. The README also advertises phone checks and 'Total >= Subtotal' (no subtotal field exists). | A-40, A-41, A-42, A-43, A-44, A-55, B-16, B-17 |
| F-07 | **Medium** | **Day-first dates are guessed month-first.** normalize_date uses dayfirst=False and fuzzy=True. Invoice 10/06/2026 with due 15/06/2026 is stored as 2026-10-06 and 2026-06-15 and raises a false INVALID; '1/2/3' silently becomes 2003-01-02. | C-09, B-09 |
| F-08 | **Medium** | **Header-only CSV/XLSX creates a garbage record.** A file with headers but no data rows falls into the text-extraction path and creates a record such as date=', email, total', total_amount=','. | C-08, D-09 |
| F-14 | **Medium** | **A missing mandatory value cannot be entered in review.** A MISSING field has no database row, so the field-edit route cannot fill it; the record can only be approved with force_override. | G-08 |
| F-09 | **Low** | **Email check is too permissive.** a@b..com, .a@b.com, a@-b.com, a@b.c and a 100-character local part are accepted. The email-validator package is already in requirements.txt but unused here. | A-13, A-14, A-15, A-16, A-57 |
| F-10 | **Low** | **No plausibility limits.** Year 1900 and 2099 dates, a total of 999,999,999,999, three-decimal amounts and tax equal to the total are all VALID (proposed rules only). | A-50, A-51, A-52, A-53, A-54 |
| F-11 | **Low** | **Reporting inconsistencies.** A numeric 0 total is reported MISSING (truthiness test); amount <= 0 is reported under the rule name DATA_CONSISTENCY; a negative total also triggers a second, cascading tax error. |  (passing for contrast: A-05, A-30, A-38) |
| F-15 | **Low** | **A negative amount printed on a PDF is dropped, not flagged.** 'Total Amount: -$500.00' is not matched by the extraction regex, so the total is silently absent and reported MISSING instead of INVALID/negative. | E-13 |

**Context for the dashboard screenshots your lead shared:**
- "Successfully Processed = 0" can be expected: the processing service moves every finished job to `NEEDS_REVIEW`, and approving the job ("Approve All Records & Complete Job") is what sets it to `COMPLETED`.
- "Extraction accuracy 100 % (43 valid of 43)": the three NEEDS_REVIEW sample jobs (PDF 8 fields + CSV 21 + XLSX 14) hold exactly 43 fields, so the figure is consistent with the sample data validating cleanly even though the PDF values are wrong (F-12).
- JOB-1 and JOB-2 show FAILED. The cause is not known; check each job's details / `error_summary` before assuming a validation problem. Retrying them from the Processing Jobs screen is the next step to try.

## 3. Not covered (limits of this evaluation)
- Browser UI testing: all tests call the code and HTTP API directly, not the web pages.
- Image uploads (PNG/JPG/TIFF) and OCR; scanned-PDF OCR accuracy belongs to the extraction owner (M3). The blank-PDF test (E-18) ran with Tesseract installed.
- Retry / Celery / scheduled-job paths, report generation, user permissions, performance and concurrent uploads.
- Document-level duplicate detection beyond byte-identical files (by design the checksum is byte-exact; U-03).
- Excel files with formulas, merged cells, or several header rows; CSV with other delimiters or encodings (see `edge_cases.md`, "Open questions").

## 4. Full results

| ID | Group | Rule type | Rule | Scenario | Description | Expected | Actual | Result | Notes |
|---|---|---|---|---|---|---|---|---|---|
| A-00 | A-Engine | Existing | BASELINE | Valid | Fully valid record | VALID | VALID | **PASS** |  |
| A-01 | A-Engine | Existing | EX-REQ-01 | Invalid | invoice_number missing | MISSING | MISSING | **PASS** | invoice_number:REQUIRED_FIELD:MISSING |
| A-02 | A-Engine | Existing | EX-REQ-01 | Invalid | invoice_number whitespace only | MISSING | MISSING | **PASS** | invoice_number:REQUIRED_FIELD:MISSING |
| A-03 | A-Engine | Existing | EX-REQ-02 | Invalid | total_amount missing | MISSING | MISSING | **PASS** | total_amount:REQUIRED_FIELD:MISSING |
| A-04 | A-Engine | Existing | EX-REQ-03 | Invalid | invoice_date missing | MISSING | MISSING | **PASS** | invoice_date:REQUIRED_FIELD:MISSING |
| A-05 | A-Engine | Existing | EX-RNG-01 | Boundary | total_amount numeric 0 (int) | INVALID/MISSING | MISSING | **PASS** | total_amount:REQUIRED_FIELD:MISSING |
| A-10 | A-Engine | Existing | EX-FMT-01 | Invalid | email 'not-an-email' | INVALID | INVALID | **PASS** | email:FORMAT_EMAIL:INVALID |
| A-11 | A-Engine | Existing | EX-FMT-01 | Invalid | email with space 'a b@c.com' | INVALID | INVALID | **PASS** | email:FORMAT_EMAIL:INVALID |
| A-12 | A-Engine | Existing | EX-FMT-01 | Invalid | email without domain dot 'a@b' | INVALID | INVALID | **PASS** | email:FORMAT_EMAIL:INVALID |
| A-13 | A-Engine | Existing | EX-FMT-01 | Invalid | email consecutive dots 'a@b..com' | INVALID | VALID | **FAIL** |  |
| A-14 | A-Engine | Existing | EX-FMT-01 | Invalid | email leading dot '.a@b.com' | INVALID | VALID | **FAIL** |  |
| A-15 | A-Engine | Existing | EX-FMT-01 | Invalid | email hyphen-leading domain 'a@-b.com' | INVALID | VALID | **FAIL** |  |
| A-16 | A-Engine | Existing | EX-FMT-01 | Invalid | email 1-char TLD 'a@b.c' | INVALID | VALID | **FAIL** |  |
| A-17 | A-Engine | Existing | EX-FMT-01 | Valid | email upper-case 'BILLING@COMPANY.COM' | VALID | VALID | **PASS** |  |
| A-18 | A-Engine | Existing | EX-FMT-01 | Valid | email plus-tag 'a+tag@company.com' | VALID | VALID | **PASS** |  |
| A-19 | A-Engine | Existing | EX-FMT-01 | Boundary | email with surrounding spaces ' a@b.com ' | VALID | VALID | **PASS** |  |
| A-20 | A-Engine | Existing | EX-FMT-02 | Invalid | invoice_date non-ISO '10/05/2026' | WARNING | WARNING | **PASS** | invoice_date:FORMAT_DATE:WARNING |
| A-21 | A-Engine | Existing | EX-FMT-02 | Invalid | due_date text 'tomorrow' | INVALID/WARNING | WARNING | **PASS** | due_date:FORMAT_DATE:WARNING |
| A-22 | A-Engine | Existing | EX-FMT-02 | Invalid | invoice_date impossible '2026-02-30' | INVALID | VALID | **FAIL** |  |
| A-23 | A-Engine | Existing | EX-FMT-02 | Invalid | invoice_date impossible '2026-13-45' | INVALID | VALID | **FAIL** |  |
| A-24 | A-Engine | Existing | EX-CON-02 | Invalid | due_date before invoice_date | INVALID | INVALID | **PASS** | due_date:DATA_CONSISTENCY:INVALID |
| A-25 | A-Engine | Existing | EX-CON-02 | Boundary | due_date equals invoice_date (boundary) | VALID | VALID | **PASS** |  |
| A-26 | A-Engine | Existing | EX-CON-02 | Invalid | due_date impossible '2026-02-30' | INVALID | VALID | **FAIL** |  |
| A-27 | A-Engine | Existing | EX-FMT-02 | Boundary | leap day '2024-02-29' (valid) | VALID | VALID | **PASS** |  |
| A-28 | A-Engine | Existing | EX-FMT-02 | Invalid | non-leap '2026-02-29' (impossible) | INVALID | VALID | **FAIL** |  |
| A-29 | A-Engine | Existing | EX-FMT-02 | Boundary | ISO timestamp '2026-04-01T10:00:00' | VALID/WARNING | WARNING | **PASS** | invoice_date:FORMAT_DATE:WARNING |
| A-30 | A-Engine | Existing | EX-RNG-01 | Invalid | total_amount negative '-50' | INVALID | INVALID | **PASS** | total_amount:DATA_CONSISTENCY:INVALID |
| A-31 | A-Engine | Existing | EX-RNG-01 | Invalid | total_amount zero '0.00' | INVALID | INVALID | **PASS** | total_amount:DATA_CONSISTENCY:INVALID |
| A-32 | A-Engine | Existing | EX-FMT-03 | Invalid | total_amount text 'abc' | INVALID | INVALID | **PASS** | total_amount:FORMAT_NUMERIC:INVALID |
| A-33 | A-Engine | Existing | EX-FMT-03 | Invalid | total_amount text 'nan' | INVALID | INVALID | **PASS** | total_amount:FORMAT_NUMERIC:INVALID |
| A-34 | A-Engine | Existing | EX-FMT-04 | Invalid | tax_amount negative '-5' | INVALID | INVALID | **PASS** | tax_amount:FORMAT_NUMERIC:INVALID |
| A-35 | A-Engine | Existing | EX-FMT-04 | Invalid | tax_amount text 'abc' | INVALID | INVALID | **PASS** | tax_amount:FORMAT_NUMERIC:INVALID |
| A-36 | A-Engine | Existing | EX-CON-01 | Invalid | tax_amount greater than total | INVALID | INVALID | **PASS** | tax_amount:DATA_CONSISTENCY:INVALID |
| A-37 | A-Engine | Existing | EX-FMT-03 | Invalid | total_amount accounting-negative '(50.00)' | INVALID | VALID | **FAIL** |  |
| A-38 | A-Engine | Existing | EX-CON-01 | Invalid | negative total with valid tax: cascading second error? | INVALID | INVALID | **PASS** | tax_amount:DATA_CONSISTENCY:INVALID; total_amount:DATA_CONSISTENCY:INVALID |
| A-39 | A-Engine | Existing | EX-RNG-01 | Boundary | total_amount lower boundary '0.01' | VALID | VALID | **PASS** |  |
| A-45 | A-Engine | Existing | EX-FMT-04 | Boundary | tax_amount zero '0' (boundary) | VALID | VALID | **PASS** |  |
| A-46 | A-Engine | Existing | EX-FMT-03 | Valid | total_amount float 1250.0 (numeric type) | VALID | VALID | **PASS** |  |
| A-47 | A-Engine | Existing | EX-FMT-03 | Valid | total_amount '$ 1,250.00 USD' (symbols/text) | VALID | VALID | **PASS** |  |
| A-48 | A-Engine | Existing | EX-FMT-04 | Boundary | blank optional tax_amount '  ' (spaces only) | VALID | INVALID | **FAIL** | tax_amount:FORMAT_NUMERIC:INVALID |
| A-49 | A-Engine | Existing | EX-FMT-02 | Boundary | date with surrounding spaces ' 2026-04-01 ' | VALID | VALID | **PASS** |  |
| A-40 | A-Engine | PRD-required | PRD-PHONE | Invalid | phone 'abc' (PRD 3.6 requires phone validation) | INVALID/MISSING/WARNING | VALID | **FAIL** |  |
| A-41 | A-Engine | PRD-required | PRD-INVNO | Invalid | invoice_number placeholder 'N/A' | INVALID/MISSING/WARNING | VALID | **FAIL** |  |
| A-42 | A-Engine | PRD-required | PRD-INVNO | Invalid | invoice_number 5000 characters | INVALID/MISSING/WARNING | VALID | **FAIL** |  |
| A-43 | A-Engine | PRD-required | PRD-INVNO | Invalid | invoice_number '<script>alert(1)</script>' | INVALID/MISSING/WARNING | VALID | **FAIL** |  |
| A-44 | A-Engine | PRD-required | PRD-CURR | Invalid | currency 'XYZ' (not an ISO code) | INVALID/MISSING/WARNING | VALID | **FAIL** |  |
| A-55 | A-Engine | PRD-required | PRD-INVNO | Invalid | invoice_number SQL-like "INV'; DROP TABLE documents;--" | INVALID/MISSING/WARNING | VALID | **FAIL** |  |
| A-56 | A-Engine | PRD-required | PRD-INVNO | Boundary | invoice_number padded '  INV-1001  ' (trim) | VALID | VALID | **PASS** |  |
| A-60 | A-Engine | Existing | EX-AGG-01 | Invalid | INVALID + MISSING + WARNING together -> INVALID wins | INVALID | INVALID | **PASS** | due_date:FORMAT_DATE:WARNING; email:FORMAT_EMAIL:INVALID; invoice_number:REQUIRED_FIELD:MISSING |
| A-61 | A-Engine | Existing | EX-AGG-01 | Invalid | MISSING + WARNING together -> MISSING wins | MISSING | MISSING | **PASS** | due_date:FORMAT_DATE:WARNING; invoice_number:REQUIRED_FIELD:MISSING |
| A-62 | A-Engine | Existing | EX-AGG-01 | Invalid | WARNING only -> WARNING | INVALID/WARNING | WARNING | **PASS** | due_date:FORMAT_DATE:WARNING |
| A-50 | A-Engine | Proposed | PR-DATE-02 | Invalid | invoice_date far future '2099-12-31' | INVALID/WARNING | VALID | **GAP** |  |
| A-51 | A-Engine | Proposed | PR-DATE-02 | Invalid | invoice_date implausibly old '1900-01-01' | INVALID/WARNING | VALID | **GAP** |  |
| A-52 | A-Engine | Proposed | PR-AMT-01 | Boundary | total_amount 999999999999 | INVALID/WARNING | VALID | **GAP** |  |
| A-53 | A-Engine | Proposed | PR-AMT-02 | Boundary | tax_amount equals total_amount | INVALID/WARNING | VALID | **GAP** |  |
| A-54 | A-Engine | Proposed | PR-AMT-04 | Invalid | total_amount 3 decimal places '10.999' | INVALID/WARNING | VALID | **GAP** |  |
| A-57 | A-Engine | Proposed | PR-FMT-01 | Boundary | email local part of 100 characters | INVALID | VALID | **GAP** |  |
| A-58 | A-Engine | Proposed | PR-ID-01 | Invalid | invoice_number with emoji 'INV-😀' | INVALID/WARNING | VALID | **GAP** |  |
| A-59 | A-Engine | Proposed | PR-ID-02 | Invalid | invoice_number without any digit 'Acme' (word, not an ID) | INVALID/WARNING | VALID | **GAP** |  |
| B-01 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: currency symbol + thousands | 1250.5 | 1250.5 | **PASS** |  |
| B-02 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: European format | 1250.5 | 1250.5 | **PASS** |  |
| B-03 | B-Normalizer | Existing | NORM-AMT | Invalid | normalize_amount: accounting negative | -50.0 or None | 50.0 | **FAIL** |  |
| B-04 | B-Normalizer | Existing | NORM-AMT | Invalid | normalize_amount: scientific notation | 100000.0 or None | 15.0 | **FAIL** |  |
| B-05 | B-Normalizer | Existing | NORM-AMT | Invalid | normalize_amount: malformed grouping | None | 555.0 | **FAIL** |  |
| B-06 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: letters only | None | None | **PASS** |  |
| B-07 | B-Normalizer | Existing | NORM-DATE | Valid | normalize_date: unambiguous dd/mm/yyyy | '2026-12-31' | '2026-12-31' | **PASS** |  |
| B-08 | B-Normalizer | Existing | NORM-DATE | Valid | normalize_date: garbage left unchanged so validator can flag it | 'garbage' | 'garbage' | **PASS** |  |
| B-09 | B-Normalizer | Proposed | PR-DATE-04 | Invalid | normalize_date: must not be silently guessed | '1/2/3' or None | '2003-01-02' | **GAP** |  |
| B-10 | B-Normalizer | Existing | NORM-DATE | Invalid | normalize_date: impossible date must not pass through as a date | None | '2026-02-30' | **FAIL** |  |
| B-11 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: comma with 3 digits = thousands (en-US) | 1250.0 | 1250.0 | **PASS** |  |
| B-12 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: comma with 2 digits = decimal (EU) | 1.25 | 1.25 | **PASS** |  |
| B-13 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: code prefix + space grouping | 12345.5 | 12345.5 | **PASS** |  |
| B-14 | B-Normalizer | Existing | NORM-AMT | Valid | normalize_amount: multi-group European | 12345678.9 | 12345678.9 | **PASS** |  |
| B-15 | B-Normalizer | Existing | NORM-DATE | Valid | normalize_date: compact YYYYMMDD | '2026-04-01' | '2026-04-01' | **PASS** |  |
| B-16 | B-Normalizer | PRD-required | PRD-CURR | Invalid | normalize_currency: unknown code must not silently become USD | 'XYZ' or None | 'USD' | **FAIL** |  |
| B-17 | B-Normalizer | PRD-required | PRD-PHONE | Invalid | normalize_phone: non-numeric text must not be kept as a phone number | None | 'abc' | **FAIL** |  |
| C-01 | C-CSV | Existing | BASELINE | Valid | CSV pipeline: clean row | VALID | VALID | **PASS** |  |
| C-02 | C-CSV | Existing | EX-DUP-01 | Invalid | Same invoice_number in a second file (exact match) | WARNING | WARNING | **PASS** | invoice_number:DUPLICATE_DETECTION:WARNING |
| C-03 | C-CSV | Existing | EX-DUP-01 | Invalid | Same invoice_number twice in ONE file (row 2) | WARNING | VALID | **FAIL** | row1=VALID row2=VALID |
| C-04 | C-CSV | Existing | EX-DUP-01 | Invalid | Duplicate invoice_number differing only by letter case | WARNING | VALID | **FAIL** |  |
| C-14 | C-CSV | Existing | EX-DUP-01 | Invalid | Same invoice_number twice in one file but NOT on adjacent rows (row 3) | WARNING | WARNING | **PASS** | rows=['VALID', 'VALID', 'WARNING'] (only the immediately preceding row is invisible to the check) |
| C-05 | C-CSV | Existing | EX-REQ-01 | Invalid | Blank invoice_number cell in CSV | MISSING | VALID | **FAIL** | stored invoice_number='nan' |
| C-06 | C-CSV | Existing | EX-REQ-02 | Invalid | Blank total_amount cell in CSV | MISSING | INVALID | **PARTIAL** | total_amount:FORMAT_NUMERIC:INVALID |
| C-07 | C-CSV | Existing | EX-FMT-04 | Boundary | Blank OPTIONAL tax_amount cell must not be an error | VALID | INVALID | **FAIL** | tax_amount:FORMAT_NUMERIC:INVALID |
| C-08 | C-CSV | Proposed | PR-FILE-01 | Invalid | CSV with headers but zero data rows | 0 records (or job flagged) | 1 record(s); job=NEEDS_REVIEW | **GAP** | data={'date': ', email, total', 'total_amount': ',', 'currency': 'USD'} |
| C-09 | C-CSV | Existing | NORM-DATE | Valid | Day-first dates read month-first -> false INVALID | VALID/WARNING | INVALID | **FAIL** | stored invoice_date=2026-10-06 due_date=2026-06-15; due_date:DATA_CONSISTENCY:INVALID |
| C-10 | C-CSV | Existing | EX-FLD-01 | Invalid | Stored FIELD status of due_date when consistency rule fails | INVALID | VALID | **FAIL** | record status=INVALID (PRD: each field carries a validation state) |
| C-11 | C-CSV | Existing | EX-REQ-03 | Invalid | Blank invoice_date cell in CSV | MISSING | WARNING | **PARTIAL** | stored invoice_date='nan'; invoice_date:FORMAT_DATE:WARNING |
| C-13 | C-CSV | Existing | EX-REQ-01 | Invalid | Every blank invoice_number is stored as the same text 'nan': later blanks collide as 'duplicates' | MISSING | WARNING | **PARTIAL** | invoice_number:DUPLICATE_DETECTION:WARNING |
| C-12 | C-CSV | Existing | EX-REQ-01 | Invalid | CSV with no recognised columns | MISSING | MISSING | **PASS** | invoice_date:REQUIRED_FIELD:MISSING; invoice_number:REQUIRED_FIELD:MISSING; total_amount:REQUIRED_FIELD:MISSING |
| D-01 | D-Excel | Existing | BASELINE | Valid | XLSX pipeline: clean row with true date/number cells | VALID | VALID | **PASS** | stored dates=2026-04-01/2026-04-30 |
| D-02 | D-Excel | Existing | EX-REQ-01 | Invalid | Blank invoice_number cell in XLSX | MISSING | VALID | **FAIL** | stored invoice_number='nan' |
| D-03 | D-Excel | Existing | EX-REQ-02 | Invalid | Blank total_amount cell in XLSX | MISSING | INVALID | **PARTIAL** | total_amount:FORMAT_NUMERIC:INVALID |
| D-04 | D-Excel | Existing | EX-FMT-03 | Invalid | Text in numeric column (XLSX) | INVALID | INVALID | **PASS** | total_amount:FORMAT_NUMERIC:INVALID |
| D-05 | D-Excel | Existing | EX-RNG-01 | Invalid | Negative numeric total (XLSX) | INVALID | INVALID | **PASS** | total_amount:DATA_CONSISTENCY:INVALID; tax_amount:FORMAT_NUMERIC:INVALID |
| D-06 | D-Excel | Existing | EX-DUP-01 | Invalid | Duplicate invoice_number inside one XLSX sheet (row 2) | WARNING | VALID | **FAIL** | row1=VALID row2=VALID |
| D-07 | D-Excel | Existing | EX-DUP-01 | Invalid | Duplicate invoice_number across two sheets (second record) | WARNING | VALID | **FAIL** | records=['VALID', 'VALID'] |
| D-08 | D-Excel | Existing | EX-FMT-02 | Invalid | Impossible calendar date (XLSX) | INVALID | VALID | **FAIL** |  |
| D-09 | D-Excel | Proposed | PR-FILE-01 | Invalid | XLSX with headers but zero data rows | 0 records (or job flagged) | 1 record(s); job=NEEDS_REVIEW | **GAP** | data={'date': ', email, total', 'total_amount': ',', 'currency': 'USD'} |
| D-10 | D-Excel | Existing | EX-FMT-01 | Invalid | Malformed email (XLSX) | INVALID | INVALID | **PASS** | email:FORMAT_EMAIL:INVALID |
| E-01 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Invalid | Repo sample PDF 1: extracted invoice number vs the number printed on the document | INV-2026-0042 | Acme | **FAIL** | record status=VALID (validation checks form, not truth) |
| E-02 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Invalid | Repo sample PDF 1: extracted total vs 'Total Amount' printed on the document | 8305.00 | 7550.00 | **FAIL** | 7550.00 is the Subtotal line |
| E-03 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Invalid | Repo sample PDF 2: extracted invoice number vs printed | GL-88491-A | Global | **FAIL** | record status=VALID |
| E-04 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Valid | Repo sample PDF 2: extracted total vs printed | 4400.00 | 4400.00 | **PASS** |  |
| E-05 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Valid | Repo sample PDF 2: extracted customer name vs printed | Apex Enterprises | Apex Enterprises support | **FAIL** |  |
| E-10 | E-PDF | Existing | BASELINE | Valid | Synthetic PDF, clean layout without a title line | VALID, invoice_number=INV-5001, total=110.00 | VALID, invoice_number=INV-5001, total=110.00 | **PASS** |  |
| E-11 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Invalid | Synthetic PDF with a title line: which text becomes the invoice number? | INV-5001 | Invoice | **FAIL** | record status=VALID |
| E-12 | E-PDF | Pipeline / extraction | PIPE-EXTRACT | Invalid | Synthetic PDF with a Subtotal line before Total | 110.00 | 100.00 | **FAIL** | record status=VALID |
| E-13 | E-PDF | Existing | EX-RNG-01 | Invalid | Negative total printed on the PDF (should be flagged as a negative amount) | INVALID | MISSING (extracted total=None) | **PARTIAL** | the minus sign stops the extractor, so the amount is dropped and reported as MISSING; total_amount:REQUIRED_FIELD:MISSING |
| E-14 | E-PDF | Existing | EX-RNG-01 | Invalid | Zero total printed on the PDF | INVALID | INVALID | **PASS** | total_amount:DATA_CONSISTENCY:INVALID |
| E-15 | E-PDF | Existing | EX-FMT-02 | Invalid | Impossible invoice date printed on the PDF | INVALID | VALID | **FAIL** | stored invoice_date='2026-02-30' |
| E-16 | E-PDF | Existing | EX-CON-01 | Invalid | Tax greater than total printed on the PDF | INVALID | INVALID | **PASS** | tax_amount:DATA_CONSISTENCY:INVALID |
| E-17 | E-PDF | Existing | EX-CON-02 | Invalid | Due date earlier than invoice date on the PDF | INVALID | INVALID | **PASS** | due_date:DATA_CONSISTENCY:INVALID |
| E-18 | E-PDF | Existing | EX-REQ-01 | Invalid | Blank PDF (no extractable text) | MISSING | MISSING | **PASS** | invoice_date:REQUIRED_FIELD:MISSING; invoice_number:REQUIRED_FIELD:MISSING; total_amount:REQUIRED_FIELD:MISSING |
| E-19 | E-PDF | Existing | EX-FMT-01 | Invalid | Text after an Email label that is not an address | email field absent or INVALID, never VALID text | email=None; status=VALID | **PASS** |  |
| U-01 | U-Upload API | Existing | EX-DOC-01 | Valid | First upload of a new file | 201 | 201 | **PASS** |  |
| U-02 | U-Upload API | Existing | EX-DOC-01 | Invalid | Re-upload identical content under another name | 409 | 409 | **PASS** | Duplicate document detected. This file has already been uploaded as 'f_original.csv' (Document #1). |
| U-03 | U-Upload API | Existing | EX-DOC-01 | Boundary | Near-identical content (1 extra byte): checksum is byte-exact, so accepted by design | 201 | 201 | **PASS** | near-duplicates are only caught later by the record-level invoice-number check |
| G-01 | G-Review | Existing | EX-REV-01 | Valid | Fixing an invalid field in the review screen | record VALID | record VALID | **PASS** |  |
| G-02 | G-Review | Existing | EX-REV-01 | Invalid | Breaking a valid field in the review screen | record INVALID | record INVALID | **PASS** |  |
| G-03 | G-Review | Existing | EX-REV-01 | Invalid | Reviewer types an impossible date | record INVALID | record VALID | **FAIL** |  |
| G-04 | G-Review | Existing | EX-REV-01 | Valid | After an edit, are the OTHER fields' stored states refreshed? | tax_amount field VALID | tax_amount field INVALID (record VALID) | **FAIL** | only the edited field's state is updated |
| G-05 | G-Review | Existing | EX-APPR-01 | Invalid | Single-record approval of an INVALID record | blocked HTTP 400 | blocked HTTP 400 | **PASS** |  |
| G-06 | G-Review | Existing | EX-APPR-01 | Invalid | Bulk approval must not approve INVALID records (docstring: 'Approve all valid records') | INVALID record NOT approved | INVALID record is_approved=True | **FAIL** | bulk route skips the status check used by the single-record route |
| G-07 | G-Review | Existing | EX-DUP-01 | Invalid | Reviewer changes an invoice number to one that already exists | record WARNING | record WARNING | **PASS** |  |
| G-08 | G-Review | Proposed | PR-REV-01 | Invalid | Can a reviewer enter a missing mandatory value? (edit needs an existing field row) | editable rows for the missing fields | 0 field rows exist for a MISSING record | **GAP** | approval is possible only with force_override |

## 5. Reproduce

```bash
# from the repository root, virtualenv active, dependencies installed
python team_contributions/M4_validation/scripts/m4_validation_probe.py --json results.json
python team_contributions/M4_validation/scripts/build_test_cases_xlsx.py results.json team_contributions/M4_validation/validation_test_cases.xlsx
python team_contributions/M4_validation/scripts/build_results_md.py results.json team_contributions/M4_validation/validation_results.md
python team_contributions/M4_validation/scripts/build_reports.py results.json team_contributions/M4_validation
```
