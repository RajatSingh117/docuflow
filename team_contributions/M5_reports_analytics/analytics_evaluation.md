# Analytics Evaluation

Reviewed on 2026-11-28 with 5 synthetic documents (4 approved, 1 failed).

## Charts and KPIs reviewed
| Item | Value shown | Check against data | Result |
|---|---|---|---|
| Processing Status Distribution (donut) | Completed vs Failed | 4 completed, 1 failed | Correct |
| Ingested File Types (bar) | CSV 1, PDF 2, PNG 1, XLSX 1 | Total 5 documents | Correct |
| Success Rate | 80.0% (4 completed / 1 failed) | 4 / (4+1) | Correct |
| Avg Processing Time | 0.59 s | (0.19 + 0.34x2 + 1.51) / 4 = 0.595 | Correct |
| Reports Generated | 3 (1 Excel / 2 PDF) | 3 files generated | Correct |
| Pipeline Performance table | CSV, PDF, PNG 100%; XLSX 0% | totals match dashboard | Correct |
| Extraction Accuracy | 100.0% (39 valid of 39) | JOB-1 invoice number "Acme" is wrong but VALID | Misleading |
| Avg Confidence | 98.2% | JOB-1 PDF shows 96%, JOB-2 PDF shows 95% | Inconsistent |

## Problems found
1. Extraction Accuracy is a validation pass rate, not accuracy against
   true values. It cannot detect wrong-but-valid data such as "Acme".
2. Confidence differs between analytics (98.2%), the app (100% for JOB-2)
   and the PDF reports (95%).
3. The donut chart has no counts or percentages on the segments, and
   shows only Completed and Failed (no review or pending status).
4. The XLSX row shows 0.0 s average duration for a failed job, with no
   failure reason anywhere on the analytics page.
5. Success rate excludes NEEDS_REVIEW jobs, so it can look better than
   the real throughput while reviews are pending.
6. Date and file-type filters and a documents-over-time trend chart
   were not seen in the reviewed screens (confirm before finalising).

## Usefulness
Good: format breakdown, confidence buckets and field health are useful.
Weak: no failure reasons, no trends, and accuracy is overstated.