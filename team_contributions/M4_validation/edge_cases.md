# Edge Cases and Boundary Conditions – DocuFlow Validation (M4)

All inputs are synthetic. "Test" refers to case IDs in `validation_test_cases.xlsx` / `validation_results.md`; results were produced by `scripts/m4_validation_probe.py` against commit `d4ef25d`. Result key: **PASS** as expected · **PARTIAL** flagged but wrong category · **FAIL** existing/PRD behaviour not met · **GAP** only a proposed rule would catch it · **INFO** observation without a pass/fail expectation.

## 1. Empty, missing and "no value" inputs

| Input | Why it matters | Expected | Actual | Test | Result |
|---|---|---|---|---|---|
| `invoice_number` absent | Mandatory field | MISSING | MISSING | A-01 | PASS |
| `invoice_number` = spaces only | Whitespace looks non-empty | MISSING | MISSING | A-02 | PASS |
| Blank invoice number cell in a **CSV** | Spreadsheet blanks are common | MISSING | **VALID**, value stored as the text `nan` | C-05 | FAIL |
| Blank invoice number cell in an **XLSX** | Same, Excel path | MISSING | **VALID**, stored as `nan` | D-02 | FAIL |
| A second blank invoice number (after C-05) | Blanks share one value `nan` | MISSING | WARNING "duplicate of `nan`" | C-13 | PARTIAL |
| Blank `total_amount` cell (CSV / XLSX) | Mandatory amount | MISSING | INVALID "cannot be parsed" | C-06, D-03 | PARTIAL |
| Blank `invoice_date` cell (CSV) | Mandatory date | MISSING | WARNING (format), value `nan` | C-11 | PARTIAL |
| Blank **optional** `tax_amount` (CSV) | Optional must not raise errors | VALID | INVALID | C-07 | FAIL (false positive) |
| `tax_amount` = spaces only | Same at engine level | VALID | INVALID | A-48 | FAIL (false positive) |
| Numeric `total_amount` = 0 (int) | Falsy value in a truthiness test | INVALID or MISSING | MISSING (reported as "missing", not "must be > 0") | A-05 | PASS (note) |
| CSV with an unknown set of columns | Wrong template | MISSING | MISSING (all three mandatory fields) | C-12 | PASS |
| PDF page with no text | Scanned/blank page | MISSING | MISSING (Tesseract was installed for this run) | E-18 | PASS |

## 2. Dates

| Input | Why it matters | Expected | Actual | Test | Result |
|---|---|---|---|---|---|
| `2026-02-30`, `2026-13-45`, `2026-02-29` | Impossible calendar dates | INVALID | VALID (engine, XLSX, PDF, review edit) | A-22, A-23, A-28, D-08, E-15, G-03 | FAIL |
| `2024-02-29` | Valid leap day | VALID | VALID | A-27 | PASS |
| `10/05/2026`, text `tomorrow` | Non-ISO values | WARNING | WARNING | A-20, A-21 | PASS |
| `2026-04-01T10:00:00` | ISO timestamp | VALID or WARNING | WARNING | A-29 | PASS |
| Date with surrounding spaces | Trimming | VALID | VALID | A-49 | PASS |
| `due_date` = `invoice_date` | Boundary of "not earlier" | VALID | VALID | A-25 | PASS |
| `due_date` one day earlier | Other side of the boundary | INVALID | INVALID | A-24 | PASS |
| `due_date` impossible (`2026-02-30`) | Comparison skipped silently (`except: pass`) | INVALID | VALID | A-26 | FAIL |
| Invoice `10/06/2026`, due `15/06/2026` (day-first) | Month-first guess | VALID | INVALID (read as 6 Oct and 15 Jun) | C-09 | FAIL (false positive) |
| `1/2/3` | Fuzzy parsing | not guessed | `2003-01-02` | B-09 | GAP |
| `20260401` | Compact format | `2026-04-01` | `2026-04-01` | B-15 | PASS |
| Real Excel date cells | Excel stores dates as datetimes | VALID | VALID, stored as `2026-04-01` | D-01 | PASS |
| Year 1900 / 2099 | Implausible dates | WARNING | VALID | A-50, A-51 | GAP |

## 3. Amounts and numbers

| Input | Why it matters | Expected | Actual | Test | Result |
|---|---|---|---|---|---|
| `-50`, `0.00` | Sign and lower bound | INVALID | INVALID | A-30, A-31 | PASS |
| `0.01` | Smallest allowed value | VALID | VALID | A-39 | PASS |
| `(50.00)` | Accounting negative | INVALID / −50 | **+50.0**, accepted | A-37, B-03 | FAIL |
| `1e5` | Scientific notation | 100000 or reject | **15.0** | B-04 | FAIL |
| `5,5,5` | Malformed grouping | reject | **555.0** | B-05 | FAIL |
| `abc`, `nan` as text | Not numbers | INVALID | INVALID | A-32, A-33, D-04 | PASS |
| `$1,250.50`, `1.250,50`, `USD 12 345.50`, `12.345.678,90` | Symbols and EU format | parsed | parsed correctly | B-01, B-02, B-13, B-14 | PASS |
| `1,250` and `1,25` | Comma as thousands vs decimal | 1250 and 1.25 | 1250.0 and 1.25 | B-11, B-12 | PASS (ambiguous by nature) |
| Float `1250.0`, `$ 1,250.00 USD` | Numeric type and text decoration | VALID | VALID | A-46, A-47 | PASS |
| `tax_amount` = 0 | Boundary of "non-negative" | VALID | VALID | A-45 | PASS |
| tax = total | Boundary of "tax ≤ total" | VALID (rule) / WARNING (proposed) | VALID | A-53 | GAP |
| tax greater than total | Inconsistent | INVALID | INVALID | A-36, E-16 | PASS |
| Negative total with a normal tax | Cascading errors | one clear error | two errors (total and tax) | A-38 | INFO (F-11) |
| `999999999999` | No upper limit | WARNING | VALID | A-52 | GAP |
| `10.999` | Three decimals | WARNING | VALID | A-54 | GAP |
| PDF text `Total Amount: -$500.00` | Minus sign | INVALID | amount dropped, reported MISSING | E-13 | PARTIAL |
| PDF text `Total Amount: $0.00` | Zero total | INVALID | INVALID | E-14 | PASS |

## 4. Identifiers, text and special characters

| Input | Why it matters | Expected | Actual | Test | Result |
|---|---|---|---|---|---|
| `N/A` as invoice number | Placeholder | flagged | VALID | A-41 | FAIL (PRD) |
| 5000-character invoice number | Length limit | flagged | VALID | A-42 | FAIL (PRD) |
| `<script>alert(1)</script>` | Markup in data | flagged | VALID | A-43 | FAIL (PRD) |
| `INV'; DROP TABLE documents;--` | SQL-like text | flagged | VALID | A-55 | FAIL (PRD) |
| `INV-😀` | Emoji / non-ASCII | flagged | VALID | A-58 | GAP |
| `Acme` (a word, no digits) | Extraction picked the wrong text | flagged | VALID | A-59 | GAP |
| `  INV-1001  ` | Padding | VALID | VALID | A-56 | PASS |
| Phone `abc` | Not a phone number | flagged | VALID; `normalize_phone` keeps `abc` | A-40, B-17 | FAIL (PRD) |
| Phone `(800) 555-0199` without country code | Normalizer behaviour | unchanged | stored as `+1 (800) 555-0199` (a country code was added) | sample PDF 2, direct call | INFO |
| Currency `XYZ`, blank or unknown | Invalid currency | flagged | VALID; `normalize_currency` silently returns `USD` | A-44, B-16 | FAIL (PRD) |

## 5. Email addresses

| Input | Expected | Actual | Test | Result |
|---|---|---|---|---|
| `not-an-email`, `a b@c.com`, `a@b` | INVALID | INVALID | A-10, A-11, A-12, D-10 | PASS |
| `a@b..com`, `.a@b.com`, `a@-b.com`, `a@b.c` | INVALID | **VALID** | A-13 to A-16 | FAIL |
| 100-character local part | INVALID | VALID | A-57 | GAP |
| `BILLING@COMPANY.COM`, `a+tag@company.com`, ` a@b.com ` | VALID | VALID | A-17, A-18, A-19 | PASS |
| PDF line `Email: not-an-email` | never stored as an email | field absent (the PDF pattern only matches address-shaped text) | E-19 | INFO |

## 6. Duplicates

| Scenario | Expected | Actual | Test | Result |
|---|---|---|---|---|
| Same invoice number in a second file | WARNING | WARNING | C-02 | PASS |
| Same number on two consecutive rows of one CSV | WARNING on row 2 | VALID | C-03 | FAIL |
| Same number on rows 1 and 3 of one CSV (one row between) | WARNING on row 3 | WARNING | C-14 | PASS |
| Same number on two consecutive rows of one XLSX sheet | WARNING on row 2 | VALID | D-06 | FAIL |
| Same number on consecutive records across two sheets | WARNING | VALID | D-07 | FAIL |
| `inv-c-1` vs stored `INV-C-1` | WARNING | VALID | C-04 | FAIL |
| Reviewer edits a number to one that exists | WARNING | WARNING | G-07 | PASS |
| Identical file bytes uploaded again | 409 | 409, message names the original file | U-02 | PASS |
| Same data plus one extra byte | accepted (checksum is byte-exact) | 201 | U-03 | PASS (by design) |

## 7. Files and structure

| Scenario | Expected | Actual | Test | Result |
|---|---|---|---|---|
| CSV / XLSX with headers only | no record, or the job flagged | one garbage record (`date=', email, total'`, `total_amount=','`) | C-08, D-09 | GAP |
| Workbook with two sheets | all rows processed | both sheets processed (D-07 shows records from both) | D-07 | INFO |
| PDF with a title line `INVOICE` above `Invoice No: INV-5001` | `INV-5001` | `Invoice` | E-11 | FAIL (extraction) |
| PDF with `Subtotal` above `Total` | total 110.00 | 100.00 (the subtotal) | E-12 | FAIL (extraction) |
| Repo sample PDF 1 | `INV-2026-0042`, total 8,305.00 | `Acme`, 7,550.00 | E-01, E-02 | FAIL (extraction) |
| Repo sample PDF 2 | `GL-88491-A`, customer `Apex Enterprises` | `Global`, `Apex Enterprises support` | E-03, E-05 | FAIL (extraction) |

## 8. Review screen and approval

| Scenario | Expected | Actual | Test | Result |
|---|---|---|---|---|
| Fix an invalid email | record becomes VALID | VALID | G-01 | PASS |
| Break a valid email | record becomes INVALID | INVALID | G-02 | PASS |
| Type an impossible date | INVALID | VALID | G-03 | FAIL |
| Fix the total so tax is fine | tax field state refreshed | tax field stays INVALID | G-04 | FAIL |
| Approve one INVALID record, no override | blocked (HTTP 400) | blocked | G-05 | PASS |
| "Approve All" with an INVALID record in the job | INVALID record stays unapproved | **approved** | G-06 | FAIL |
| Enter a value for a missing mandatory field | possible | impossible (no field row exists) | G-08 | GAP |

## Open questions and not yet tested
- **Images (PNG/JPG/TIFF) and OCR quality** – owned by the extraction role; not tested here.
- **CSV variants:** semicolon or tab delimiters, quoted line breaks, byte-order marks, non-UTF-8 files (the processor falls back to latin-1 without telling the user).
- **Excel variants:** formulas, merged cells, multiple header rows, hidden sheets, dates stored as text.
- **Very large values and files:** `1e308`-sized numbers, files close to the 20 MB limit, thousands of rows (performance).
- **Concurrency:** two simultaneous uploads of the same file or the same invoice number (race between check and insert).
- **Unicode:** look-alike characters, right-to-left text, combining marks in invoice numbers and names.
- **Time zones:** timestamps near midnight in a date field.
- **Retry behaviour:** whether a retried job duplicates its own earlier records or flags them as duplicates.
- **Locale:** whether amounts and dates should follow a configurable locale (see F-07 and BR-03).
