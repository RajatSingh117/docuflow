## Dashboard Observations (before generating reports)

Test data: 5 synthetic documents (PDF, CSV, XLSX, image). Date: 2026-11-28.

### Dashboard states observed
| Stage | Total | Success | Failed | Awaiting review | Avg time |
|---|---|---|---|---|---|
| Initial (seeded) | 3 | 0 | 1 | 2 | 0.0 s |
| After JOB-4 approved | 4 | 1 (50%) | 1 (50%) | 2 | 0.52 s |
| After all reviews approved | 5 | 4 (80%) | 1 (20%) | 0 | 0.59 s |

### Findings
1. Approved jobs count as "Successfully Processed". Jobs with status
   NEEDS_REVIEW are counted as neither success nor failure.
2. Success rate = Successful / (Successful + Failed), not Successful / Total.
   At the second stage it showed 50% while only 1 of 4 documents was approved
   (25% of total). This can overstate success while the review queue is large.
3. Average processing time includes only approved jobs. NEEDS_REVIEW jobs
   are excluded (shown as 0.0 s when none are approved).
4. Duplicate upload test: re-uploading sample_invoice_1.pdf was rejected
   with "Duplicate document detected (Document #1)". Duplicate detection works.
5. Total documents counts all stored documents regardless of status.

### To confirm
Check the formulas in app/services/analytics_service.py (read only) and
record the exact code lines here.

## JOB-1 (sample_invoice_1.pdf): Report vs App

| Field | App (review page) | Excel / PDF | Match? |
|---|---|---|---|
| Invoice Number | Acme | Acme | Yes |
| Invoice Date | 2026-03-15 | 2026-03-15 | Yes |
| Due Date | 2026-04-15 | 2026-04-15 | Yes |
| Total Amount | 7550.00 | 7,550.00 USD | Yes |
| Email | contact@acmesupplies.com | contact@acmesupplies.com | Yes |
| Confidence | fields 98% (Currency 86%) | 96% | Yes (about the average) |

Result: the reports are accurate against the approved record.

### Data quality issues found (not report bugs)
1. Invoice Number was extracted as "Acme", which is a company name. The
   validator marked it VALID at 98% confidence. The rule only checks uniqueness.
2. Raw values contain stray label text ("2026-03-15 Due Date",
   "2026-04-15 Status"), so the extractor captured neighbouring labels.
3. The record has both "Invoice Date" and "Date" fields with the same value.
4. Company / Client is empty ("—") in both reports.
5. Phone is extracted and shown in the app but is not in the PDF.

## JOB-2 (sample_invoices.csv): Report vs App

| Check | App (review page) | PDF | Match? |
|---|---|---|---|
| Record count | 3 | 3 | Yes |
| INV-CSV-101 | 2026-01-10 / 2026-02-10, 1250.00, Atlas Cloud Inc, billing@atlascloud.com | same | Yes |
| INV-CSV-102 | 2026-01-15 / 2026-02-15, 3400.50, Beacon Media LLC, accounts@beaconmedia.com | same | Yes |
| INV-CSV-103 | 2026-01-20 / 2026-02-20, 920.00, Crestview Partners, finance@crestview.org | same | Yes |
| Confidence | 100% on all fields | 95% per record | No |
| Currency | not present in approved data | USD | Needs check |
| Tax Amount | 125.00 / 340.05 / 92.00 | not shown | Omitted |
| Duration | (check job page) | 0.19 s | To verify |

Result: all business values match the app. Differences are in confidence
(95% vs 100%), a USD currency not found in approved data, and Tax Amount
(and Phone for JOB-1) being left out of the report.