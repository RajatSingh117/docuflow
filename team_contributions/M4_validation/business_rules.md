# Proposed Business Rules – Document Processing and Data Verification (M4)

**Status: PROPOSED – none of the rules in Part 2 is implemented in DocuFlow.** Part 1 lists the controls that already exist so the two are never confused. Technical validation rules are in `validation_rules.md`; this file describes the *policy* behind them: what the business should decide, and how the system should behave when data is doubtful. Values marked *(assumption)* are starting points that the business owner must confirm. They are not facts about the company.

## Part 1 – Controls that already exist (verified in the code)

| Control | Where | Notes |
|---|---|---|
| Duplicate **document** rejected (same SHA-256) with HTTP 409 | `app/api/documents.py` | Tested: U-02 |
| Upload type, size (20 MB) and file-signature checks | `app/services/document_service.py` | Covered by the repo's own edge-case tests |
| Single-record approval blocked for INVALID/MISSING unless `force_override` | `review_service.approve_record` | Tested: G-05 |
| Audit log for uploads, manual field corrections (old and new value), approvals (including the override flag) | `AuditLog` | Code reading |
| Human review stage: every finished job ends in `NEEDS_REVIEW` until approved | `processing_service.py` | Code reading |
| Role-based access (Admin, Processing Manager, Viewer) | `require_manager_or_admin` etc. | Not tested by M4 |

Observation: the sample file `sample_payroll.xlsx` actually contains invoice columns (`invoice_number`, `total_amount`, …). The system currently has one mandatory-field list for every document type, so payroll or other document types have no rules of their own.

## Part 2 – Proposed business rules

| ID | Rule (what the business decides) | Proposed system behaviour | Parameters *(assumptions)* | Related technical rules | Priority |
|---|---|---|---|---|---|
| BR-01 | **Mandatory fields depend on the document type.** | Invoice: invoice number, invoice date, total amount are mandatory; currency and company name are recommended (WARNING if missing). Each other document type (payroll, receipt…) gets its own list before it is accepted. | Lists per document type to be agreed | EX-REQ-01 to 03, PR-REQ-01 | High |
| BR-02 | **Amounts must add up.** | When a subtotal is available: subtotal + tax must equal total within a tolerance; otherwise INVALID. A tax rate outside a plausible band is a WARNING. | Tolerance ±0.01 *(assumption)*; tax-rate band 0–30 % *(assumption, depends on jurisdiction)* | PR-CON-03, PR-AMT-02 | High |
| BR-03 | **Dates must make business sense.** | Invoice date not more than N days in the future and not older than N years; payment term not longer than N days; ambiguous `dd/mm` dates need confirmation instead of a silent guess. The organisation chooses one date-order convention. | Future limit 7 days, age limit 5 years, term limit 365 days *(all assumptions)*; day-first or month-first *(decision needed)* | PR-DATE-01 to 04 | High |
| BR-04 | **Duplicate policy in three levels.** | (a) Identical file → block (exists). (b) Same invoice number from the same vendor → WARNING and a reviewer must decide. (c) Same vendor + number + total + date → treat as a duplicate record and hold it until a reviewer rejects or overrides it. Matching ignores letter case, spaces and punctuation, and covers duplicates inside one file. | Which level blocks and which only warns *(decision needed)* | EX-DOC-01, EX-DUP-01, PR-DUP-01 to 03 | High |
| BR-05 | **High-value documents need a stricter review.** | Totals above a threshold are flagged WARNING and may be approved only by an Admin (or by two people). | Threshold *(business to set)* | PR-AMT-01 | Medium |
| BR-06 | **Currency policy.** | Only approved currencies are accepted; an unknown currency is never silently replaced by a default; mixed currencies inside one record are flagged. | Approved list *(business to set)* | PR-FMT-03 | Medium |
| BR-07 | **Confidence gates the review.** | Field confidence ≥ 85 %: normal. 60–84 %: WARNING. < 60 %: `NEEDS_REVIEW` and cannot be auto-approved. This matches the bands already shown on the Analytics page. | Bands as on the Analytics page | PR-CONF-01 | Medium |
| BR-08 | **Approval and override policy.** | INVALID and MISSING records are never approved in bulk. A single override requires an Admin or Manager, a written reason, and is logged. WARNING records need an explicit acknowledgement. | Who may override *(decision needed)* | EX-APPR-01, PR-APPR-01 | High |
| BR-09 | **Identifier quality.** | Invoice numbers follow an accepted pattern (length, characters, at least one digit); placeholders such as `N/A`, `TBD`, `0`, `nan` count as missing. Optionally learn the usual pattern per vendor and warn on deviations. | Pattern per vendor (later phase) | PR-ID-01, PR-ID-02 | Medium |
| BR-10 | **Unusable files are rejected clearly.** | A file with no data rows, no recognised columns, or no extractable text fails the job with a readable reason instead of creating a placeholder record. | – | PR-FILE-01 | Medium |
| BR-11 | **Corrections are traceable.** | Keep the original extracted value, the corrected value, who corrected it and why (a reason field). Partly exists (old/new value, user, time); a reason is not recorded. | – | EX-REV-01 | Medium |
| BR-12 | **Missing mandatory data can be supplied.** | A reviewer can enter a value for a mandatory field that was not extracted; it is validated like any other value and logged. | – | PR-REV-01 | Medium |
| BR-13 | **Accuracy is measured, not assumed.** | Report two separate figures: *validation pass rate* (how many fields passed the rules) and *extraction accuracy* (how many match a ground-truth sample). Track the detection rate and false-positive rate on a labelled sample each release. | Sample size and frequency *(business to set)* | – | Medium |
| BR-14 | **Documents must not wait forever.** | Documents in `NEEDS_REVIEW` for more than N days are highlighted on the dashboard. | N = 5 working days *(assumption)* | – | Low |

## Part 3 – Decisions needed from the team lead / business owner
1. Date-order convention (day-first or month-first) and the date limits in BR-03.
2. Which duplicate level blocks and which only warns (BR-04).
3. Who may override an INVALID record, and whether a reason is mandatory (BR-08).
4. The high-value threshold and the approved currency list (BR-05, BR-06).
5. The mandatory-field lists for each document type other than invoices (BR-01).
6. Whether the "Extraction Accuracy" KPI should be renamed or redefined (BR-13; see F-12).
