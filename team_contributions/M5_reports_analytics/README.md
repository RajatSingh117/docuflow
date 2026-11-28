# M5 - Reports & Analytics

Role: verify the reporting system, check report accuracy, and evaluate analytics.
Scope: work done only inside this folder. No changes to app/.
Data: synthetic sample files only (5 documents: PDF x2, CSV, XLSX, PNG).

## Files
| File | Purpose |
|---|---|
| kpi_definitions.md | 10 KPIs with formula, purpose, data source |
| report_test_cases.xlsx | 22 test cases for PDF and Excel reports |
| report_accuracy_analysis.md | Reports compared with application data |
| analytics_evaluation.md | Review of dashboard and analytics charts |
| improvement_suggestions.md | Proposed reports, KPIs and fixes |
| sample_reports/ | 1 Excel and 2 PDF reports generated from the app |

## Method
1. Ran DocuFlow locally and seeded synthetic data.
2. Approved extracted records and generated Excel and PDF reports.
3. Compared report values with the review pages and dashboard.
4. Checked dashboard and analytics numbers against the data.

## Main findings
- Business values (invoice numbers, dates, totals, emails, company names)
  in reports match the application for JOB-1 and JOB-2.
- Confidence in PDFs (95%) differs from the app (100%) for JOB-2.
- Tax Amount and Phone are in the app but not in reports.
- Reports show pipeline "auto" instead of the real pipeline.
- JOB-1 invoice number was extracted as "Acme" and still marked VALID.
- "Extraction Accuracy 100%" measures validation passes, not true accuracy.
- Success rate excludes jobs waiting for review.

## Notes
- kpi_analysis.md and report_testing_results.md were already in this
  folder before this work. They reference a job (JOB-SAMPLE-01) that does
  not exist in the app, so their results were not verified here.
- Not yet tested: empty-data report, failed-job report, download
  permissions by role, formula checks in analytics_service.py.