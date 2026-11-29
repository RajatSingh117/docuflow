# Duplicate Detection Test Log

All results were produced by `scripts/m4_validation_probe.py` against commit `d4ef25d` (synthetic data). Rule IDs refer to `validation_rules.md`.

## 1. Document-level checksum deduplication (EX-DOC-01)
- **Algorithm:** SHA-256 of the uploaded bytes, checked in `POST /api/documents/upload`.
- **Method:** real HTTP calls through FastAPI's `TestClient` against a temporary database and storage folder.

| Test ID | Scenario | Expected | Actual | Status |
|---|---|---|---|---|
| U-01 | First upload of a new CSV | 201 | 201 | PASS |
| U-02 | Identical bytes re-uploaded under a different file name (earlier template entry `DUP-DOC-01`) | 409 | 409 | PASS |
| U-03 | Same data plus one extra byte (checksum is byte-exact, so accepted by design) | 201 | 201 | PASS |

Result: the document-level check works for byte-identical files, and the response names the original file. Near-identical files are accepted and can only be caught later by the record-level check below.

## 2. Record-level deduplication on the invoice number (EX-DUP-01)
- **Field:** `invoice_number`; a duplicate is a WARNING.

| Test ID | Scenario | Expected | Actual | Status |
|---|---|---|---|---|
| C-02 | Same invoice number in a second CSV file (exact match) | WARNING | WARNING | PASS |
| C-14 | Same number twice in one CSV, one row apart (rows 1 and 3) | WARNING | WARNING | PASS |
| C-03 | Same number on two CONSECUTIVE rows of one CSV (row 2) | WARNING | VALID | FAIL |
| C-04 | Same number differing only by letter case (`inv-c-1` vs `INV-C-1`) | WARNING | VALID | FAIL |
| D-06 | Same number on two consecutive rows of one XLSX sheet | WARNING | VALID | FAIL |
| D-07 | Same number on consecutive records across two sheets of one workbook | WARNING | VALID | FAIL |
| G-07 | Reviewer edits an invoice number to one that already exists | record WARNING | record WARNING | PASS |

Result: duplicates **across files**, duplicates **separated by at least one row**, and duplicates created by a **review edit** are flagged; a duplicate on the **immediately preceding row** and **case variants** are not. The cause was confirmed in a scratch experiment: sessions are created with `autoflush=False`, and a row's fields are flushed only when the next row is saved, which happens after that next row was validated (with autoflush on, the consecutive duplicate is flagged WARNING). See F-04 and `improvement_suggestions.md` item 5.

## 3. Not covered
- Composite duplicate records (same vendor + number + amount + date): no implementation found (PRD-DUPREC).
- Concurrent uploads of the same file (race between the checksum check and the insert).