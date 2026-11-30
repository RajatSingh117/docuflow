"""Single source of truth for M4 findings (used by build_test_cases_xlsx.py and the markdown reports)."""

# (id, severity, title, detail, [test ids])
FINDINGS = [
    ("F-01", "High", "Blank cells in CSV/XLSX are stored as the text 'nan'",
     "A blank invoice_number is accepted as VALID with the value 'nan'; later blank invoice numbers then collide as 'duplicates' of 'nan'. "
     "A blank total_amount is reported as 'cannot be parsed' instead of MISSING, a blank invoice_date as a format WARNING, "
     "and a blank OPTIONAL tax_amount is wrongly flagged INVALID.",
     ["C-05", "C-06", "C-07", "C-11", "C-13", "D-02", "D-03", "A-48"]),
    ("F-02", "High", "Amount normalizer misreads some values",
     "normalize_amount('(50.00)') returns +50.0 (accounting negative loses its sign), '1e5' returns 15.0 and '5,5,5' returns 555.0. "
     "A negative total written in brackets therefore passes as a valid positive amount.",
     ["A-37", "B-03", "B-04", "B-05"]),
    ("F-03", "High", "Impossible calendar dates pass validation",
     "2026-02-30, 2026-02-29 and 2026-13-45 are accepted because only the digit pattern is checked (CSV, XLSX, PDF and the review screen). "
     "The due-vs-invoice comparison is silently skipped when a date cannot be parsed.",
     ["A-22", "A-23", "A-26", "A-28", "B-10", "D-08", "E-15", "G-03"]),
    ("F-04", "High", "Duplicate detection misses consecutive rows and case variants",
     "An identical invoice number in a second file is flagged (works), and so is a duplicate that is two or more rows away in the same file (C-14). "
     "A duplicate on the IMMEDIATELY PRECEDING row is missed in a CSV (C-03), in an XLSX sheet (D-06) and across consecutive sheets (D-07), and so is a duplicate "
     "that differs only by letter case (C-04). Cause confirmed by a scratch experiment: app/database.py creates sessions with autoflush=False and the processor "
     "flushes a row's fields only when the next row is saved, which happens after that next row has been validated; with autoflush=True the consecutive duplicate is flagged WARNING.",
     ["C-02", "C-03", "C-04", "C-14", "D-06", "D-07", "G-07"]),
    ("F-05", "Medium", "Field-level validation state is unreliable",
     "processing_service.py stores the FIRST outcome for a field (variable named worst_status), so a due_date with an INVALID consistency "
     "result is stored as VALID. After a review edit only the edited field's state is refreshed, leaving other fields stale. "
     "Analytics 'Extraction accuracy' and 'Validation Field Health' are computed from these stored field states.",
     ["C-10", "G-04"]),
    ("F-06", "Medium", "PRD-required checks are missing",
     "The PRD (section 3.6) requires phone, invoice-number format and currency validation. None exist: 'abc' phone, 'N/A', a 5000-character "
     "number, a script tag or SQL text as invoice number, and currency 'XYZ' are all VALID; normalize_currency silently turns any unknown or blank currency into USD, and normalize_phone keeps 'abc' as a phone value and prepends '+1' to 10-digit numbers. The README also advertises phone checks and 'Total >= Subtotal' (no subtotal field exists).",
     ["A-40", "A-41", "A-42", "A-43", "A-44", "A-55", "B-16", "B-17"]),
    ("F-07", "Medium", "Day-first dates are guessed month-first",
     "normalize_date uses dayfirst=False and fuzzy=True. Invoice 10/06/2026 with due 15/06/2026 is stored as 2026-10-06 and 2026-06-15 and "
     "raises a false INVALID; '1/2/3' silently becomes 2003-01-02.",
     ["C-09", "B-09"]),
    ("F-08", "Medium", "Header-only CSV/XLSX creates a garbage record",
     "A file with headers but no data rows falls into the text-extraction path and creates a record such as date=', email, total', total_amount=','.",
     ["C-08", "D-09"]),
    ("F-09", "Low", "Email check is too permissive",
     "a@b..com, .a@b.com, a@-b.com, a@b.c and a 100-character local part are accepted. The email-validator package is already in requirements.txt but unused here.",
     ["A-13", "A-14", "A-15", "A-16", "A-57"]),
    ("F-10", "Low", "No plausibility limits",
     "Year 1900 and 2099 dates, a total of 999,999,999,999, three-decimal amounts and tax equal to the total are all VALID (proposed rules only).",
     ["A-50", "A-51", "A-52", "A-53", "A-54"]),
    ("F-11", "Low", "Reporting inconsistencies",
     "A numeric 0 total is reported MISSING (truthiness test); amount <= 0 is reported under the rule name DATA_CONSISTENCY; a negative total also "
     "triggers a second, cascading tax error.",
     ["A-05", "A-30", "A-38"]),
    ("F-12", "High", "Wrong but well-formed values are accepted as VALID",
     "Sample PDF 1 is extracted with invoice_number 'Acme' (real: INV-2026-0042) and total 7550.00 (the Subtotal; real total 8,305.00); sample PDF 2 gives invoice_number 'Global'. "
     "All are VALID, because validation checks form, not truth. The three NEEDS_REVIEW sample jobs hold 8 + 21 + 14 = 43 fields, matching the '43 valid of 43 / 100 % extraction accuracy' "
     "on the Analytics page: that KPI is a validation pass rate, not true accuracy.",
     ["E-01", "E-02", "E-03", "E-05", "E-11", "E-12", "A-59"]),
    ("F-13", "High", "Bulk 'Approve All Records' bypasses the validation guard",
     "approve_record() blocks INVALID/MISSING records unless force_override is set, but approve_job_records() (the 'Approve All Records & Complete Job' button) "
     "approves every record in the job with no status check, although its docstring says 'approve all valid records'.",
     ["G-05", "G-06"]),
    ("F-14", "Medium", "A missing mandatory value cannot be entered in review",
     "A MISSING field has no database row, so the field-edit route cannot fill it; the record can only be approved with force_override.",
     ["G-08"]),
    ("F-15", "Low", "A negative amount printed on a PDF is dropped, not flagged",
     "'Total Amount: -$500.00' is not matched by the extraction regex, so the total is silently absent and reported MISSING instead of INVALID/negative.",
     ["E-13"]),
]

SEVERITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}
TEST_TO_FINDING = {}
for fid, _sev, _t, _d, tests in FINDINGS:
    for t in tests:
        TEST_TO_FINDING.setdefault(t, []).append(fid)
