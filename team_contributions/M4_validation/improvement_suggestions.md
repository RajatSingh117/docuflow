# Improvement Suggestions – DocuFlow Validation (M4)

These are **suggestions only**. Nothing in `app/` was changed (the team lead asked for approval first). Rule IDs refer to `validation_rules.md`, finding IDs (F-xx) and test IDs to `validation_results.md` / `validation_test_cases.xlsx`.

## How the suggestions were checked

To avoid giving untested advice, the main fixes were applied to a **scratch copy** of the repository (never to the real repo) and both test sets were re-run:

| Check | Current `main` | Scratch copy with the fixes |
|---|---|---|
| Repo's own test suite (`pytest tests`) | 86 passed | **86 passed** (no regressions) |
| M4 harness, 126 cases | 67 PASS · 5 PARTIAL · 42 FAIL · 12 GAP | **103 PASS · 1 PARTIAL · 12 FAIL · 10 GAP** |
| Clean sample CSV / XLSX | VALID | VALID (unchanged) |
| Sample PDFs 1 and 2 | VALID (with wrong invoice numbers) | **WARNING** – the wrong invoice number is now flagged for review |

The exact changes are in `proposed_fixes.patch` (6 files, about +100 / −25 lines). `git apply --check` confirms it applies cleanly to the unmodified `main`. **It is provided for the lead's review and is not part of the application.** The last column of `validation_test_cases.xlsx` shows, case by case, what changes with the patch.

**Cases that still do not pass with the patch** (need a design decision or work beyond it): A-16 and A-57 (see item 8), B-10, B-16, B-17, C-09, E-01, E-02, E-03, E-05, E-11, E-12, E-13 and the proposed-rule gaps A-50 to A-54, B-09, C-08, D-09, G-08. **One result gets worse by design:** A-33 (total `"nan"`) changes from INVALID to MISSING, because the text `nan` is now treated as an empty value; it is still flagged.

## Priority 1 – fix first (small changes, high impact, verified)

| # | Recommendation | Fixes | Why it matters | Where | Effort | Proven by (cases that flip to PASS) |
|---|---|---|---|---|---|---|
| 1 | **Treat blank cells as empty, not as the text `nan`.** Convert with `df = df.astype(object).where(df.notna(), None)` when reading CSV/Excel, and make the engine treat `nan`, `null`, `none`, `n/a`, `-` as empty. | F-01 | Today a row with no invoice number is accepted as VALID. | `csv_processor.py`, `excel_processor.py`, `engine.py` | S | C-05, C-06, C-07, C-11, C-13, D-02, D-03, A-48 |
| 2 | **Check that dates are real calendar dates** (try `datetime.strptime(value, "%Y-%m-%d")` after the pattern check). | F-03 | `2026-02-30` is currently accepted everywhere, and the due-date comparison is silently skipped for it. | `engine.py` | S | A-22, A-23, A-26, A-28, D-08, E-15, G-03 |
| 3 | **Fix amount parsing:** read `(50.00)` as −50, reject scientific notation (`1e5`) and malformed grouping (`5,5,5`), but keep Indian grouping (`1,00,000`) working. | F-02 | A negative total in brackets currently passes as a positive amount. | `normalizers.py` | S | A-37, B-03, B-04, B-05 (15 amount formats re-checked, including `₹ 1,00,000.00`) |
| 4 | **Bulk approval must respect validation status.** In the patch, "Approve All" skips INVALID/MISSING records and keeps the job open. Alternatively refuse with an error. This is a product decision for the lead. | F-13 | The button currently bypasses the guard that the single-record route enforces. | `review_service.py` | S | G-06 |
| 5 | **Make duplicate detection complete:** flush each row's fields before validating the next row, and compare invoice numbers case-insensitively. | F-04 | A duplicate on the immediately preceding row is missed (duplicates further apart are found, C-14). Cause confirmed: sessions use `autoflush=False`, so the previous row's fields are not yet visible. | `processing_service.py`, `engine.py` | S | C-03, C-04, D-06, D-07 |
| 6 | **Store the worst outcome per field, and refresh all fields after an edit.** | F-05 | The dashboard's "Validation Field Health" and "Extraction accuracy" are calculated from stored field states, which currently hide failures. | `processing_service.py`, `review_service.py` | S | C-10, G-04 |

Caveats for items 4–5: the patch uses `func.lower(...)` in the duplicate query, which cannot use a normal index. For large tables a better design is a stored, normalised key column (needs a migration). Item 1 was verified with pandas 3.1.1 only; re-run on the team's pandas version.

## Priority 2 – next (moderate effort)

| # | Recommendation | Fixes | Notes |
|---|---|---|---|
| 7 | **Implement the checks the PRD requires:** invoice-number format, phone, currency (PR-ID-01, PR-FMT-02, PR-FMT-03). | F-06 | Verified in the patch: A-40 to A-44, A-55, A-58. Limits (1–32 characters, 7–15 phone digits, the currency list) are assumptions to confirm with the business owner. `normalize_currency` still turns unknown values into USD and `normalize_phone` still keeps `abc` and adds `+1` (B-16, B-17 remain failing): decide whether the normalizers should refuse instead of guessing. |
| 8 | **Stricter email validation.** Use the already-installed `email-validator`, **plus** explicit checks. | F-09 | Verified: the library fixes A-13 to A-15, but version 2.4.0 still accepts `a@b.c` and a 100-character local part (A-16, A-57), so add a local-part length limit (≤ 64) and a TLD length rule. |
| 9 | **Make wrong-but-well-formed extractions visible** (with the extraction owner, M3): a Subtotal line must not be read as the Total; a title line such as `INVOICE` must not become the invoice number; extract the subtotal and check subtotal + tax = total (PR-CON-03); require at least one digit in an invoice number (PR-ID-02). | F-12 | Verified partly: the digit rule makes the sample PDFs show WARNING (E-01, E-03, E-11 now flag). The Subtotal-as-Total error (E-02, E-12) stays hidden until the arithmetic rule exists. |
| 10 | **Rename or redefine the "Extraction Accuracy" KPI.** Show it as "Validation pass rate", or compute true accuracy against a ground-truth set (for example M3's expected extractions, if provided). | F-12 | The figure on the Analytics page (43 of 43 = 100 %) counts fields that passed validation, not fields that are correct. |
| 11 | **Ambiguous dates:** make day-first a setting and raise a WARNING when `dd/mm` is ambiguous instead of guessing. | F-07 | Removes the false INVALID in C-09. Not in the patch (needs a locale decision; day-first is the norm in many regions). |
| 12 | **Reject header-only files** with a clear message ("no data rows") instead of creating a garbage record. | F-08 | C-08, D-09. Not in the patch. |
| 13 | **Let reviewers enter a missing mandatory value.** Create placeholder field rows for required fields that were not extracted. | F-14 | G-08. Needs an API and UI change. |
| 14 | **PDF extraction of negative amounts:** allow a minus sign or brackets in the amount pattern so the value is reported as negative, not silently dropped. | F-15 | E-13. Extraction owner (M3). |

## Priority 3 – later

- **Business plausibility limits** (date window, maximum amount, tax-rate band, payment term): see `business_rules.md` (BR-03, BR-05). All need configurable thresholds.
- **Composite duplicate key** (vendor + invoice number + total + date) for PRD "duplicate records" (PR-DUP-03).
- **Use field confidence in validation** (PR-CONF-01): the Analytics page already defines < 60 % as "Low / Flagged", but the validation engine never sees confidence.
- **Consistent rule names and messages:** an amount ≤ 0 is reported under `DATA_CONSISTENCY`; a numeric `0` total is reported as "missing"; a negative total also triggers a second tax error (F-11).
- **Show the failure reason on the Processing Jobs screen** for FAILED jobs, so users do not have to open the details.

## Testing and documentation recommendations
1. **Turn the M4 harness into regression tests** (for example `tests/validation/`) once the fixes are approved, so each fixed case stays fixed. The harness already has the expected result for every case.
2. **Pin and document the pandas version** (`requirements.txt` only says `>=2.2.0`), because blank-cell handling depends on it.
3. **Correct the README:** it advertises phone validation and "Total ≥ Subtotal", neither of which exists in `app/`.
4. **Existing tests are mostly "happy path".** The 22 validation/edge-case tests passed while all the gaps above existed; add negative cases (impossible dates, blank cells, duplicates in one file, bulk approval of invalid records).

## How to review the patch (for the lead)
```bash
git apply --check team_contributions/M4_validation/proposed_fixes.patch   # dry run, changes nothing
git apply team_contributions/M4_validation/proposed_fixes.patch           # only if approved, on a separate branch
pytest tests -q
python team_contributions/M4_validation/scripts/m4_validation_probe.py
```
