#!/usr/bin/env python3
"""Generate validation_report.md and duplicate_detection_tests.md from the probe JSON.

    python build_reports.py results.json ..        # second argument = the M4 folder
"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import build_test_cases_xlsx as b  # noqa: E402


def main(json_path, out_dir):
    R = json.loads(Path(json_path).read_text(encoding="utf-8"))
    by = {r["id"]: r for r in R}
    det = [r for r in R if r["detect"] and b.rule_type(r) in ("Existing", "PRD-required")]
    ok = lambda r: r["result"] in ("PASS", "PARTIAL")
    tot, got = len(det), sum(map(ok, det))
    strict = sum(r["result"] == "PASS" for r in det)
    fp = [r["id"] for r in R if r["scenario"] in ("Valid", "Boundary") and r["expected"].startswith("VALID")
          and r["result"] != "PASS" and r["actual"].startswith(("INVALID", "WARNING", "MISSING"))]
    tmpl = collections.OrderedDict([
        ("Required Fields", ["Required fields"]), ("Date Formats", ["Dates"]),
        ("Email / Phone / Invoice-number Formats", ["Email / phone / invoice-number format"]),
        ("Amount & Currency Range", ["Amounts and currency"]), ("Duplicate Invoices / Documents", ["Duplicates"]),
        ("Review & approval workflow (extra)", ["Review and approval"]),
        ("Record status precedence (extra)", ["Status aggregation"])])
    rows = []
    for name, cats in tmpl.items():
        sub = [r for r in det if b.category(r["rule"]) in cats]
        d = sum(map(ok, sub))
        miss = [r["id"] for r in sub if r["result"] == "FAIL"]
        rows.append(f"| {name} | {len(sub)} | {d} | {d / len(sub) * 100:.0f} | {'Missed: ' + ', '.join(miss) if miss else 'All detected'} |")
    rep = f"""# Validation Detection Rate Report

Formula (PRD section 8.4): **Validation Detection Rate = Correctly detected invalid values ÷ Total known invalid values × 100.**
Source: `scripts/m4_validation_probe.py` against commit `d4ef25d`; details in `validation_results.md` and `validation_test_cases.xlsx`. All data is synthetic.

## 1. Executive Summary
- Total synthetic test cases run: **{len(R)}** (of these, {tot} are known-invalid values that an existing or PRD-required rule should flag)
- Known invalid values: **{tot}**
- Invalid values flagged by the validation system: **{got}** ({strict} under the correct category, {got - strict} flagged under the wrong category)
- False positives (valid input wrongly flagged): **{len(fp)}** ({', '.join(fp)})
- **Validation Detection Rate: {got / tot * 100:.1f} %** (counting wrong-category flags as detected) · strict rate **{strict / tot * 100:.1f} %**

**Read with care:** the test set was built to probe tricky inputs and find gaps, so this rate describes *this test set*, not the share of all real-world errors DocuFlow catches. The PRD does not set a target rate, so none is assumed here.

## 2. Validation Rule Breakdown
| Rule Category | Injected Errors | Detected Errors | Detection Rate (%) | Notes |
|---|---|---|---|---|
{chr(10).join(rows)}

"Detected" counts PASS and PARTIAL results. Missed cases per category are listed so each can be traced to a finding (F-xx) in `validation_results.md`.
"""
    (Path(out_dir) / "validation_report.md").write_text(rep, encoding="utf-8")

    def row(i, sc):
        r = by[i]
        return f"| {i} | {sc} | {r['expected']} | {r['actual']} | {r['result']} |"
    dup = f"""# Duplicate Detection Test Log

All results were produced by `scripts/m4_validation_probe.py` against commit `d4ef25d` (synthetic data). Rule IDs refer to `validation_rules.md`.

## 1. Document-level checksum deduplication (EX-DOC-01)
- **Algorithm:** SHA-256 of the uploaded bytes, checked in `POST /api/documents/upload`.
- **Method:** real HTTP calls through FastAPI's `TestClient` against a temporary database and storage folder.

| Test ID | Scenario | Expected | Actual | Status |
|---|---|---|---|---|
{row('U-01', 'First upload of a new CSV')}
{row('U-02', 'Identical bytes re-uploaded under a different file name (earlier template entry `DUP-DOC-01`)')}
{row('U-03', 'Same data plus one extra byte (checksum is byte-exact, so accepted by design)')}

Result: the document-level check works for byte-identical files, and the response names the original file. Near-identical files are accepted and can only be caught later by the record-level check below.

## 2. Record-level deduplication on the invoice number (EX-DUP-01)
- **Field:** `invoice_number`; a duplicate is a WARNING.

| Test ID | Scenario | Expected | Actual | Status |
|---|---|---|---|---|
{row('C-02', 'Same invoice number in a second CSV file (exact match)')}
{row('C-14', 'Same number twice in one CSV, one row apart (rows 1 and 3)')}
{row('C-03', 'Same number on two CONSECUTIVE rows of one CSV (row 2)')}
{row('C-04', 'Same number differing only by letter case (`inv-c-1` vs `INV-C-1`)')}
{row('D-06', 'Same number on two consecutive rows of one XLSX sheet')}
{row('D-07', 'Same number on consecutive records across two sheets of one workbook')}
{row('G-07', 'Reviewer edits an invoice number to one that already exists')}

Result: duplicates **across files**, duplicates **separated by at least one row**, and duplicates created by a **review edit** are flagged; a duplicate on the **immediately preceding row** and **case variants** are not. The cause was confirmed in a scratch experiment: sessions are created with `autoflush=False`, and a row's fields are flushed only when the next row is saved, which happens after that next row was validated (with autoflush on, the consecutive duplicate is flagged WARNING). See F-04 and `improvement_suggestions.md` item 5.

## 3. Not covered
- Composite duplicate records (same vendor + number + amount + date): no implementation found (PRD-DUPREC).
- Concurrent uploads of the same file (race between the checksum check and the insert).
"""
    (Path(out_dir) / "duplicate_detection_tests.md").write_text(dup, encoding="utf-8")
    print("reports written:", len(R), "cases; detection", f"{got / tot * 100:.1f}%", f"strict {strict / tot * 100:.1f}%", "FP", len(fp))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
