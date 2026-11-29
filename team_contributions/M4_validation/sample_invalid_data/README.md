# Synthetic invalid files for manual UI testing (M4)

Upload these through **Upload Document**, process them, and open **Review & Approvals** to see the result on screen (screenshots make good evidence for the PR). All values are synthetic.

## `invalid_invoices.csv` – what the pipeline stores for each row
These results come from running the file through DocuFlow's real processing code (commit `d4ef25d`, pandas 3.1.1). Checked in the browser : all 8 statuses matched (see `../ui_verification.md`).

| Row | Invoice no. | What is wrong | Expected status | Status observed | Rule |
|---|---|---|---|---|---|
| 1 | INV-UI-001 | Nothing (control) | VALID | VALID | – |
| 2 | *(blank)* | Missing mandatory invoice number | MISSING | **VALID** (stored as the text `nan`) | EX-REQ-01 / F-01 |
| 3 | INV-UI-003 | Impossible date 2026-02-30 | INVALID | **VALID** | EX-FMT-02 / F-03 |
| 4 | INV-UI-004 | Negative total −250 | INVALID | INVALID (total, plus a second tax error) | EX-RNG-01 |
| 5 | INV-UI-005 | Email `not-an-email` | INVALID | INVALID | EX-FMT-01 |
| 6 | INV-UI-006 | Tax 150 is greater than total 100 | INVALID | INVALID | EX-CON-01 |
| 7 | INV-UI-007 | Due date before invoice date | INVALID | INVALID | EX-CON-02 |
| 8 | INV-UI-001 | Same invoice number as row 1 (seven rows apart) | WARNING | WARNING (duplicate) | EX-DUP-01 |

Rows 2 and 3 are the interesting ones: the system accepts them as valid.

## `header_only.csv`
Column headers and no data rows. Expected: no record, or a clear "no data" message. Observed (script and browser): one placeholder record with the values `date=", email, total"` and `total_amount=","` (finding F-08).