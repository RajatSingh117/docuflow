# Improvement Suggestions

All items below are suggestions ("Proposed"), not existing features.

## Report improvements
1. Add Tax Amount and Phone to the PDF/Excel so reports match the approved record.
2. Make confidence in reports match the app (95% in PDF vs 100% in app for JOB-2).
3. Show the real pipeline type (reports say "auto").
4. Add a combined report across many jobs, with a summary page.
5. Add summary KPIs inside reports (success rate, total records, processing time).
6. Show timestamps in local time as well as UTC.
7. Do not show a default currency (USD) when the approved data has none.

## Analytics improvements
1. Rename "Extraction Accuracy" to "Validation Pass Rate", or measure true
   accuracy against labelled ground truth.
2. Add a "Needs Review" segment to the status donut, and show counts and
   percentages on the chart.
3. Add date range and file-type filters.
4. Add a documents-over-time trend chart.
5. Show a failure reason for failed jobs (for example the XLSX failure).
6. Show the success rate both ways: of finished jobs and of all documents.

## Additional KPIs (Proposed)
| KPI | Formula | Purpose |
|---|---|---|
| Review backlog | Count of NEEDS_REVIEW jobs | Shows work waiting for people |
| Avg review time | Approval time - completion time | Shows human bottleneck |
| Failure reasons breakdown | Count of failed jobs grouped by error | Shows what to fix |
| P95 processing time | 95th percentile of job duration | Shows slow outliers |
| Duplicate upload rate | Rejected duplicates / total uploads | Shows upload quality |
| Reports per day | Count of reports by date | Shows report usage |
| Edited-field rate | Edited fields / total fields | Shows extraction quality |
| Invalid-but-approved rate | Wrong values approved / approved records | Shows review quality |

## Data quality issues for the team
1. JOB-1 invoice number extracted as "Acme" but marked VALID.
2. Raw values contain label text ("2026-03-15 Due Date").
3. Company / Client is empty for JOB-1.
4. Duplicate date fields (Invoice Date and Date).