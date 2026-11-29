# Validation Rules – DocuFlow (M4)

**Scope:** `app/validators/engine.py` (`ValidationEngine`), the normalizers in `app/extractors/normalizers.py`, and how `app/services/processing_service.py` and `app/services/review_service.py` store and re-run validation.
**Baseline:** repository commit `d4ef25d` (`main`).
**Evidence:** every "Actual" value was observed by running `scripts/m4_validation_probe.py`. Case IDs such as `A-13` or `C-03` refer to rows in `validation_test_cases.xlsx` and `validation_results.md`. All data is synthetic.

The document has three clearly separated parts:

| Part | Meaning |
|---|---|
| **1. Existing rules** | Implemented in the DocuFlow code today (`EX-…`) |
| **2. PRD-required, not implemented** | The PRD (section 3.6) requires it, but no code exists (`PRD-…`) |
| **3. Proposed rules** | New suggestions by M4. **Not implemented – never treat as existing behaviour** (`PR-…`) |

**Status legend:** Pass = actual matches expected · Partial = works for some inputs or paths, fails for others · Fail = expected behaviour not met · Gap = proposed rule, not implemented.

**Validation states used by the system:** `VALID`, `WARNING`, `INVALID`, `MISSING` (the engine never emits `NEEDS_REVIEW`). Record status precedence (`compute_record_status`): INVALID > MISSING > WARNING > VALID (verified: A-60 to A-62).

---

## Part 1 – Existing rules (implemented in DocuFlow)

| Rule ID | Field | Validation condition | Valid example | Invalid example | Expected system behaviour | Actual system behaviour (observed) | Status |
|---|---|---|---|---|---|---|---|
| EX-REQ-01 | `invoice_number` | Must be present and non-blank after trimming | `INV-1001` | *(missing)*, `"   "`, blank spreadsheet cell | `MISSING` | Engine: `MISSING` for missing and whitespace (A-01, A-02); blank PDF → `MISSING` (E-18). **Blank CSV/XLSX cell is stored as the text `nan` and accepted as VALID** (C-05, D-02); further blanks then collide as duplicates of `nan` (C-13). | **Partial** |
| EX-REQ-02 | `total_amount` | Must be present and non-empty | `1250.00` | *(missing)*, blank cell | `MISSING` | Engine: `MISSING` (A-03); numeric `0` reported as `MISSING` rather than "must be > 0" (A-05). Blank CSV/XLSX cell → `INVALID` "cannot be parsed" instead of `MISSING` (C-06, D-03). | **Partial** |
| EX-REQ-03 | `invoice_date` (or alias `date`) | At least one must be present | `2026-04-01` | *(both missing)*, blank cell | `MISSING` | Engine: `MISSING` (A-04). Blank CSV cell is stored as `nan` and gives only a format `WARNING` (C-11). | **Partial** |
| EX-FMT-01 | `email` | Regex `^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$` | `billing@company.com`, `A@B.COM`, `a+tag@b.com` | `not-an-email`, `a b@c.com`, `a@b`, `a@b..com`, `.a@b.com`, `a@-b.com`, `a@b.c` | `INVALID` | Gross errors → `INVALID` (A-10 to A-12, D-10); valid forms accepted (A-17 to A-19). Subtle malformed addresses **accepted as VALID** (A-13 to A-16). | **Partial** |
| EX-FMT-02 | `invoice_date`, `due_date`, `date` | Shape must be `YYYY-MM-DD` (digit pattern only) | `2026-04-01`, `2024-02-29` | `10/05/2026`, `tomorrow`, `2026-02-30`, `2026-02-29`, `2026-13-45` | Non-ISO → `WARNING`; impossible dates → `INVALID` | Non-ISO text → `WARNING` (A-20, A-21); leap day accepted (A-27). **Impossible calendar dates pass as VALID** on every path: engine, XLSX, PDF (A-22, A-23, A-28, D-08, E-15). | **Partial** |
| EX-FMT-03 | `total_amount` | Must parse to a number via `normalize_amount` | `1250.00`, `$ 1,250.00 USD` | `abc`, `nan`, `(50.00)` | Unparseable → `INVALID`; negative → `INVALID` | Text → `INVALID` (A-32, A-33, D-04); symbols/float accepted (A-46, A-47). Normalizer defects: `(50.00)` becomes **+50.0** so it passes (A-37, B-03); `1e5` becomes 15.0 (B-04); `5,5,5` becomes 555.0 (B-05). | **Partial** |
| EX-RNG-01 | `total_amount` | Parsed value must be > 0 | `0.01` | `0.00`, `-50` | `INVALID` | `INVALID` for `-50` and `0.00` (A-30, A-31), XLSX (D-05) and PDF zero (E-14); boundary `0.01` accepted (A-39). Reported under rule name `DATA_CONSISTENCY` (F-11). A negative total on a PDF is dropped by the extractor and shown as `MISSING` (E-13). | **Pass** (engine) |
| EX-FMT-04 | `tax_amount` | If present: must parse and be ≥ 0 | `125.00`, `0` | `-5`, `abc` | `INVALID` | `INVALID` for both (A-34, A-35); `0` accepted (A-45). **A blank or whitespace-only optional value is flagged `INVALID` (false positive)** (A-48, C-07, D-05 note). | **Partial** |
| EX-CON-01 | `tax_amount` vs `total_amount` | `tax_amount` must not exceed `total_amount` | tax 125, total 1250 | tax 5000, total 1250 | `INVALID` | `INVALID` (A-36, E-16). Equal values accepted. A negative total additionally triggers this rule (cascading second error, A-38). | **Pass** |
| EX-CON-02 | `due_date` vs `invoice_date` | `due_date` must not be earlier than `invoice_date` | due 04-30, invoice 04-01 | due 03-01, invoice 04-01 | `INVALID` | `INVALID` for ISO dates (A-24, E-17); equal dates accepted (A-25). **Check silently skipped when a date cannot be parsed** (impossible due date passes, A-26). **False positive** when `dd/mm/yyyy` dates are read month-first (C-09). | **Partial** |
| EX-DUP-01 | `invoice_number` | Warn if the same value exists in another extracted record (exact, trimmed match) | a new unique number | same number already stored | `WARNING` | Identical number in a second file → `WARNING` (C-02); also after a review edit (G-07). A duplicate two or more rows away in the same file is also flagged (C-14). **Not detected** when the duplicate is on the immediately preceding row of a CSV (C-03), of an XLSX sheet (D-06) or on consecutive sheets (D-07), or when only letter case differs (C-04). Cause confirmed: the previous row's fields are not yet flushed when the next row is validated (`autoflush=False`). | **Partial** |
| EX-AGG-01 | record status | Precedence INVALID > MISSING > WARNING > VALID | – | – | Worst status wins | Confirmed (A-60, A-61, A-62). | **Pass** |
| EX-FLD-01 | every stored field | Each field row stores its own validation state (PRD 3.6) | – | – | Field state reflects its worst outcome | `processing_service.py` stores the **first** outcome (variable named `worst_status`). A `due_date` with an INVALID consistency result is stored as `VALID` (C-10). | **Fail** |
| EX-REV-01 | edited field + record | Editing a field in the review screen re-runs validation for the whole record | – | – | Record and all field states refreshed | Record status updates correctly after fixing or breaking a value (G-01, G-02) and duplicates are re-checked (G-07). **Only the edited field's own state is refreshed; other fields stay stale** (G-04). An impossible date typed by a reviewer is accepted (G-03). | **Partial** |
| EX-APPR-01 | record approval | INVALID / MISSING records cannot be approved without `force_override` | – | approve an INVALID record | Blocked with HTTP 400 | Single-record approval is blocked (G-05). **"Approve All Records & Complete Job" approves every record, including INVALID ones** (G-06). | **Partial** |
| EX-DOC-01 | uploaded file | SHA-256 duplicate-document check; HTTP 409 on upload | new file | same bytes uploaded again | Upload rejected | New file → 201 (U-01); same bytes under another name → **409** with the original file name (U-02). Checksum is byte-exact, so a file with one extra byte is accepted (U-03). | **Pass** |

Note: when `ValidationEngine` is created without a database session (as in the unit tests), EX-DUP-01 is inactive by design.

---

## Part 2 – Required by the PRD but not implemented

| Rule ID | Field | Validation condition (PRD 3.6) | Valid example | Invalid example | Expected behaviour | Actual behaviour (observed) | Status |
|---|---|---|---|---|---|---|---|
| PRD-PHONE | `phone` | Phone numbers must be validated | `+1 (415) 555-0132` | `abc` | `INVALID` or `WARNING` | Phone is extracted and reformatted, never validated – `abc` → VALID (A-40) and `normalize_phone` keeps `abc` as the value (B-17). It also prepends `+1` to a 10-digit number that had no country code (observed on sample PDF 2: `(800) 555-0199` stored as `+1 (800) 555-0199`). The README also lists phone checks as a feature. | **Fail** |
| PRD-INVNO | `invoice_number` | Invoice number format must be validated | `INV-1001` | `N/A`, 5000 characters, `<script>alert(1)</script>`, `INV'; DROP TABLE documents;--` | `INVALID` or `WARNING` | All accepted as VALID (A-41, A-42, A-43, A-55). Only non-blank is checked. Trimming works (A-56). | **Fail** |
| PRD-CURR | `currency` | Currency values must be validated | `USD` | `XYZ` | `INVALID` or `WARNING` | Engine does not check currency – `XYZ` → VALID (A-44). `normalize_currency` silently maps any unknown or blank value to `USD` (B-16). | **Fail** |
| PRD-DUPREC | whole record | Duplicate *records* must be detected, not only invoice numbers | – | same vendor + number + amount + date twice | `WARNING` | Only invoice-number matching exists (EX-DUP-01); no composite check found in code review. Not separately tested. | **Fail** (code review) |

README inconsistency (documentation, not a validation rule): the README advertises "Total ≥ Subtotal". No `subtotal` field or subtotal rule exists anywhere in `app/`.

---

## Part 3 – Proposed rules (NOT implemented)

These are M4 suggestions. The "Actual" column shows what the current system does with such input. Thresholds marked *(assumption)* must be confirmed with the business owner.

| Rule ID | Field | Proposed validation condition | Valid example | Invalid example | Expected behaviour (if implemented) | Actual (current system) | Status |
|---|---|---|---|---|---|---|---|
| PR-DATE-01 | all dates | Must be a real calendar date (`datetime.strptime`), not just the digit pattern | `2026-02-28` | `2026-02-30`, `2026-02-29`, `2026-13-45` | `INVALID` | Accepted as VALID (A-22, A-23, A-28, B-10, D-08, E-15, G-03) | Gap |
| PR-DATE-02 | `invoice_date` | Plausible window, e.g. not older than 5 years or more than 7 days in the future *(assumption)* | `2026-04-01` | `1900-01-01`, `2099-12-31` | `WARNING` | Accepted as VALID (A-50, A-51) | Gap |
| PR-DATE-03 | `due_date` | Payment term within a configurable maximum, e.g. ≤ 365 days after invoice date *(assumption)* | due 30 days after | due 20 years after | `WARNING` | Not checked | Gap |
| PR-DATE-04 | all dates | Ambiguous `dd/mm` vs `mm/dd` values and fuzzy guesses (`1/2/3`) must not be accepted silently; raise `WARNING`; make day-first a setting | `2026-06-10` | `10/06/2026`, `1/2/3` | `WARNING` | Month-first guess; false INVALID (C-09); `1/2/3` → 2003-01-02 (B-09) | Gap |
| PR-AMT-01 | `total_amount` | Configurable upper bound for review *(assumption)* | `1250.00` | `999999999999` | `WARNING` | Accepted as VALID (A-52) | Gap |
| PR-AMT-02 | `tax_amount` | Tax strictly less than total and within a plausible rate band *(assumption)* | tax 10 % of subtotal | tax = total | `WARNING` | Equal values accepted (A-53) | Gap |
| PR-AMT-03 | amounts | Interpret `(50.00)` as −50 and reject scientific notation `1e5` and malformed grouping `5,5,5` (fix for F-02) | `1,250.50` | `(50.00)`, `1e5`, `5,5,5` | `INVALID` (or parse to −50) | `+50.0`, `15.0`, `555.0` (B-03, B-04, B-05, A-37) | Gap |
| PR-AMT-04 | amounts | At most 2 decimal places (currency-aware) | `10.99` | `10.999` | `WARNING` | Accepted as VALID (A-54) | Gap |
| PR-CON-03 | `subtotal`, `tax_amount`, `total_amount` | When a subtotal is extracted: subtotal + tax = total within a small tolerance. Requires extracting the subtotal | 7550 + 755 = 8305 | total 7550 with tax 755 | `INVALID` | No subtotal field; PDF 1's total is read as the subtotal and accepted (E-02) | Gap |
| PR-FMT-01 | `email` | Stricter check: no leading/consecutive dots, no hyphen at start of a domain label, TLD ≥ 2 letters, local part ≤ 64 characters (`email-validator` is already in `requirements.txt` but not used here) | `a.b@c.com` | `a@b..com`, `.a@b.com`, `a@-b.com`, `a@b.c` | `INVALID` | Accepted as VALID (A-13 to A-16, A-57) | Gap |
| PR-FMT-02 | `phone` | 7–15 digits (E.164 style) after cleaning | `+14155550132` | `abc`, `123` | `INVALID` | Not validated (A-40) | Gap |
| PR-FMT-03 | `currency` | Must be a supported ISO 4217 code; unknown values must not silently become USD | `INR` | `XYZ` | `WARNING` | Not validated (A-44) | Gap |
| PR-ID-01 | `invoice_number` | Length 3–32, allowed characters `A-Z a-z 0-9 - _ /`, reject placeholders (`N/A`, `NULL`, `TBD`, `0`, `nan`) | `INV-1001` | `N/A`, `<script>…`, 5000 chars, emoji | `INVALID` | Accepted as VALID (A-41 to A-43, A-55, A-58) | Gap |
| PR-ID-02 | `invoice_number` | Must contain at least one digit (catches words such as `Acme`, `Invoice`, `Global` taken from the wrong place on a PDF) | `GL-88491-A` | `Acme` | `WARNING` | Accepted as VALID (A-59, E-01, E-03, E-11) | Gap |
| PR-REQ-01 | mandatory fields | Treat `nan`, `null`, `none`, `n/a`, `-` as empty | `INV-1001` | `nan` | `MISSING` | Blank spreadsheet cell stored as `nan` and accepted (C-05, D-02, C-13, C-11) | Gap |
| PR-REQ-02 | optional fields | Empty optional values are skipped, not flagged | blank `tax_amount` | – | `VALID` | Flagged `INVALID` (C-07, A-48) | Gap |
| PR-DUP-01 | `invoice_number` | Detect duplicates within the same file and workbook, including consecutive rows | two consecutive rows, same number | – | `WARNING` on the later row | Missed for consecutive rows (C-03, D-06, D-07); found when rows are further apart (C-14) | Gap |
| PR-DUP-02 | `invoice_number` | Case/whitespace/punctuation-insensitive matching | `INV-1001` vs `inv 1001` | – | `WARNING` | Not detected (C-04) | Gap |
| PR-DUP-03 | whole record | Composite key: vendor + invoice number + total + date | – | identical combination | `WARNING` | Not implemented | Gap |
| PR-FILE-01 | file | A file with no data rows must fail or be flagged, not create a placeholder record | – | header-only CSV/XLSX | Job flagged, 0 records | 1 garbage record created (C-08, D-09) | Gap |
| PR-STATE-01 | stored field state | Field state must be the worst of all its outcomes, and all fields refresh after an edit | – | – | `INVALID` | Stored as `VALID`; stale after edit (C-10, G-04) | Gap |
| PR-APPR-01 | job approval | "Approve all" must skip or refuse INVALID/MISSING records and require an explicit override with a reason | – | job with an INVALID record | INVALID record stays unapproved | Approved (G-06) | Gap |
| PR-REV-01 | review screen | Allow a reviewer to enter a value for a MISSING mandatory field | – | record with no `invoice_number` | Editable placeholder row | No field row exists, cannot be edited (G-08) | Gap |
| PR-CONF-01 | low-confidence fields | Fields with confidence < 0.60 force `NEEDS_REVIEW` (the Analytics page already defines < 60 % as "Low / Flagged") | – | – | `NEEDS_REVIEW` | Engine receives values only, not confidence | Gap |
