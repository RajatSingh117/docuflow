#!/usr/bin/env python3
"""Build validation_test_cases.xlsx from the JSON written by m4_validation_probe.py --json.

    python m4_validation_probe.py --json results.json
    python build_test_cases_xlsx.py results.json ../validation_test_cases.xlsx [patched_results.json]

The optional third argument is the JSON from running the probe against a scratch copy with
proposed_fixes.patch applied; it fills the last column ("with proposed fixes").
"""
import json
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).parent))
from findings import FINDINGS, TEST_TO_FINDING, SEVERITY_ORDER  # noqa: E402

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(name=FONT, bold=True, color="FFFFFF", size=10)
BODY = Font(name=FONT, size=10)
BOLD = Font(name=FONT, size=10, bold=True)
TITLE = Font(name=FONT, size=14, bold=True)
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
WRAP = Alignment(wrap_text=True, vertical="top")
GREEN, YELLOW, RED, GREY = "C6EFCE", "FFEB9C", "FFC7CE", "D9D9D9"


def category(rule):
    if rule.startswith("EX-REQ"):
        return "Required fields"
    if rule in ("EX-FMT-02", "EX-CON-02", "NORM-DATE", "PR-DATE-04", "PR-DATE-02"):
        return "Dates"
    if rule in ("EX-FMT-01", "PRD-PHONE", "PRD-INVNO", "PR-FMT-01", "PR-ID-01", "PR-ID-02"):
        return "Email / phone / invoice-number format"
    if rule in ("EX-FMT-03", "EX-FMT-04", "EX-RNG-01", "EX-CON-01", "PRD-CURR", "NORM-AMT", "PR-AMT-01", "PR-AMT-02", "PR-AMT-04"):
        return "Amounts and currency"
    if rule in ("EX-DUP-01", "EX-DOC-01"):
        return "Duplicates"
    if rule in ("EX-APPR-01", "EX-REV-01", "PR-REV-01"):
        return "Review and approval"
    if rule == "EX-AGG-01":
        return "Status aggregation"
    if rule == "PIPE-EXTRACT":
        return "Extraction accuracy (context)"
    if rule == "EX-FLD-01":
        return "Field-level state"
    if rule == "PR-FILE-01":
        return "Empty / unusual files"
    return "Baseline control"


def rule_type(r):
    if r["rule"] == "PIPE-EXTRACT":
        return "Pipeline / extraction"
    if r["kind"] == "PROPOSED":
        return "Proposed"
    if r["rule"].startswith("PRD-"):
        return "PRD-required"
    return "Existing"


def style_header(ws, row, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font, cell.fill, cell.border = HDR_FONT, HDR_FILL, BORDER
        cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")


def main(json_path, out_path, patched_path=None):
    results = json.loads(Path(json_path).read_text(encoding="utf-8"))
    patched = {r["id"]: r["result"] for r in json.loads(Path(patched_path).read_text(encoding="utf-8"))} if patched_path else {}
    wb = Workbook()

    # ---------------------------------------------------------------- README
    ws = wb.active
    ws.title = "README"
    ws["A1"], ws["A1"].font = "DocuFlow – Validation Test Cases (M4)", TITLE
    lines = [
        ("Purpose", "Valid and invalid test scenarios for the EXISTING DocuFlow validation system, with expected and actual results."),
        ("Baseline", "Repository 'main' at commit d4ef25d. app/ was not modified. All data is synthetic."),
        ("Source of results", "Actual results come from scripts/m4_validation_probe.py (re-runnable). This workbook is generated from its JSON output by scripts/build_test_cases_xlsx.py."),
        ("Sheets", "Test Cases = every scenario | Summary = live formulas over Test Cases | Findings = prioritised defects with the test cases that prove them."),
        ("Rule Type", "Existing = implemented rule | PRD-required = required by PRD 3.6 but NOT implemented | Proposed = M4 suggestion, NOT implemented | Pipeline / extraction = extraction accuracy context (M3 area)."),
        ("Status: PASS", "Actual behaviour matches the expectation."),
        ("Status: PARTIAL", "The problem was flagged, but under the wrong category or for the wrong reason."),
        ("Status: FAIL", "An existing rule or PRD-required check does not behave as expected."),
        ("Status: GAP", "A proposed (not implemented) rule would be needed to catch this. Not a defect in existing behaviour."),
        ("Scenario type", "Valid = should be accepted | Invalid = should be flagged | Boundary = edge of an allowed range or unusual input."),
        ("Detection test = Y", "Counts toward the PRD 8.4 Validation Detection Rate (an invalid value that should be flagged as a non-VALID record status)."),
        ("False positive = Y", "A valid or boundary input that the system wrongly flagged."),
        ("Last column", "'Result with proposed fixes' comes from running the same tests on a scratch copy of the repo with proposed_fixes.patch applied. It is NOT current DocuFlow behaviour; nothing was changed in app/."),
        ("Caution", "The test set is deliberately weighted toward tricky inputs, so the detection rate describes this test set, not the share of all real-world errors the system catches."),
        ("Environment", "Python 3.12, pandas 3.1.1. Blank-cell behaviour depends on the pandas version: re-run the script on your own machine and compare."),
    ]
    for i, (k, v) in enumerate(lines, start=3):
        ws.cell(row=i, column=1, value=k).font = BOLD
        c = ws.cell(row=i, column=2, value=v)
        c.font, c.alignment = BODY, WRAP
        ws.cell(row=i, column=1).alignment = WRAP
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 120

    # ---------------------------------------------------------------- Test Cases
    tc = wb.create_sheet("Test Cases")
    headers = ["Test ID", "Group", "Rule Type", "Rule ID", "Category", "Field", "Scenario", "Input", "Description",
               "Expected Result", "Actual Result", "Status", "Evidence / Notes", "Finding Ref",
               "Detection test (Y/N)", "False positive (Y/N)", "Result with proposed fixes (scratch copy only)"]
    tc.append(headers)
    style_header(tc, 1, len(headers))
    for r in results:
        flagged = r["actual"] in ("INVALID", "WARNING", "MISSING") or r["actual"].startswith(("INVALID", "WARNING", "MISSING"))
        fp = (r["scenario"] in ("Valid", "Boundary") and r["expected"].startswith("VALID")
              and r["result"] != "PASS" and flagged)
        # C-09 expects "VALID/WARNING" and starts with VALID too
        tc.append([
            r["id"], r["group"], rule_type(r), r["rule"], category(r["rule"]), r["field"], r["scenario"],
            r["input"], r["description"], r["expected"], r["actual"], r["result"], r["note"],
            ", ".join(TEST_TO_FINDING.get(r["id"], [])),
            "Y" if (r["detect"] and rule_type(r) in ("Existing", "PRD-required")) else "N",
            "Y" if fp else "N",
            patched.get(r["id"], "not run"),
        ])
    last = tc.max_row
    widths = [8, 14, 18, 14, 26, 18, 10, 38, 48, 28, 32, 10, 52, 12, 12, 12, 20]
    for i, w in enumerate(widths, start=1):
        tc.column_dimensions[get_column_letter(i)].width = w
    for row in tc.iter_rows(min_row=2, max_row=last):
        for c in row:
            c.font, c.alignment, c.border = BODY, WRAP, BORDER
    tc.freeze_panes = "B2"
    tc.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{last}"
    rng = f"L2:L{last}"
    tc.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"PASS"'], fill=PatternFill("solid", bgColor=GREEN)))
    tc.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"PARTIAL"'], fill=PatternFill("solid", bgColor=YELLOW)))
    tc.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"FAIL"'], fill=PatternFill("solid", bgColor=RED)))
    tc.conditional_formatting.add(rng, CellIsRule(operator="equal", formula=['"GAP"'], fill=PatternFill("solid", bgColor=GREY)))

    rng2 = f"Q2:Q{last}"
    tc.conditional_formatting.add(rng2, CellIsRule(operator="equal", formula=['"PASS"'], fill=PatternFill("solid", bgColor=GREEN)))
    tc.conditional_formatting.add(rng2, CellIsRule(operator="equal", formula=['"PARTIAL"'], fill=PatternFill("solid", bgColor=YELLOW)))
    tc.conditional_formatting.add(rng2, CellIsRule(operator="equal", formula=['"FAIL"'], fill=PatternFill("solid", bgColor=RED)))
    tc.conditional_formatting.add(rng2, CellIsRule(operator="equal", formula=['"GAP"'], fill=PatternFill("solid", bgColor=GREY)))

    # ---------------------------------------------------------------- Summary (formulas)
    sm = wb.create_sheet("Summary")
    sm["A1"], sm["A1"].font = "Summary (live formulas over the 'Test Cases' sheet)", TITLE
    R = lambda col: f"'Test Cases'!${col}$2:${col}${last}"

    def put(ws, cell, value, font=BODY, fmt=None, fill=None):
        ws[cell] = value
        ws[cell].font = font
        ws[cell].border = BORDER
        if fmt:
            ws[cell].number_format = fmt
        if fill:
            ws[cell].fill = fill

    # overall
    r0 = 3
    for j, h in enumerate(["Overall", "Count"]):
        put(sm, f"{'AB'[j]}{r0}", h, HDR_FONT, fill=HDR_FILL)
    for i, st in enumerate(["PASS", "PARTIAL", "FAIL", "GAP"], start=r0 + 1):
        put(sm, f"A{i}", st, BOLD)
        put(sm, f"B{i}", f'=COUNTIF({R("L")},A{i})')
    put(sm, f"A{r0 + 5}", "Total test cases", BOLD)
    put(sm, f"B{r0 + 5}", f"=SUM(B{r0 + 1}:B{r0 + 4})", BOLD)

    if patched:
        for j, h in enumerate(["With proposed fixes (scratch copy, NOT current behaviour)", "Count"]):
            put(sm, f"{'DE'[j]}{r0}", h, HDR_FONT, fill=HDR_FILL)
        for i, st in enumerate(["PASS", "PARTIAL", "FAIL", "GAP"], start=r0 + 1):
            put(sm, f"D{i}", st, BOLD)
            put(sm, f"E{i}", f'=COUNTIF({R("Q")},D{i})')
        put(sm, f"D{r0 + 5}", "Total", BOLD)
        put(sm, f"E{r0 + 5}", f"=SUM(E{r0 + 1}:E{r0 + 4})", BOLD)

    # by rule type
    r1 = r0 + 8
    types = ["Existing", "PRD-required", "Proposed", "Pipeline / extraction"]
    for j, h in enumerate(["By rule type", "PASS", "PARTIAL", "FAIL", "GAP", "Total"]):
        put(sm, f"{get_column_letter(j + 1)}{r1}", h, HDR_FONT, fill=HDR_FILL)
    for i, t in enumerate(types, start=r1 + 1):
        put(sm, f"A{i}", t, BOLD)
        for j, st in enumerate(["PASS", "PARTIAL", "FAIL", "GAP"], start=2):
            put(sm, f"{get_column_letter(j)}{i}", f'=COUNTIFS({R("C")},$A{i},{R("L")},"{st}")')
        put(sm, f"F{i}", f"=SUM(B{i}:E{i})", BOLD)

    # by group
    r2 = r1 + len(types) + 3
    groups = sorted({r["group"] for r in results})
    for j, h in enumerate(["By test group", "PASS", "PARTIAL", "FAIL", "GAP", "Total"]):
        put(sm, f"{get_column_letter(j + 1)}{r2}", h, HDR_FONT, fill=HDR_FILL)
    for i, g in enumerate(groups, start=r2 + 1):
        put(sm, f"A{i}", g, BOLD)
        for j, st in enumerate(["PASS", "PARTIAL", "FAIL", "GAP"], start=2):
            put(sm, f"{get_column_letter(j)}{i}", f'=COUNTIFS({R("B")},$A{i},{R("L")},"{st}")')
        put(sm, f"F{i}", f"=SUM(B{i}:E{i})", BOLD)

    # detection rate (PRD 8.4)
    r3 = r2 + len(groups) + 3
    for j, h in enumerate(["Validation Detection Rate (PRD 8.4)", "Value"]):
        put(sm, f"{'AB'[j]}{r3}", h, HDR_FONT, fill=HDR_FILL)
    put(sm, f"A{r3 + 1}", "Known invalid values (Existing + PRD-required, detection tests)")
    put(sm, f"B{r3 + 1}", f'=COUNTIFS({R("O")},"Y")')
    put(sm, f"A{r3 + 2}", "Detected (PASS)")
    put(sm, f"B{r3 + 2}", f'=COUNTIFS({R("O")},"Y",{R("L")},"PASS")')
    put(sm, f"A{r3 + 3}", "Detected but wrong category (PARTIAL)")
    put(sm, f"B{r3 + 3}", f'=COUNTIFS({R("O")},"Y",{R("L")},"PARTIAL")')
    put(sm, f"A{r3 + 4}", "Detection rate, counting PARTIAL as detected = (PASS + PARTIAL) / known", BOLD)
    put(sm, f"B{r3 + 4}", f"=IF(B{r3 + 1}=0,0,(B{r3 + 2}+B{r3 + 3})/B{r3 + 1})", BOLD, "0.0%")
    put(sm, f"A{r3 + 5}", "Strict detection rate = PASS / known", BOLD)
    put(sm, f"B{r3 + 5}", f"=IF(B{r3 + 1}=0,0,B{r3 + 2}/B{r3 + 1})", BOLD, "0.0%")
    put(sm, f"A{r3 + 6}", "Known invalid values, Existing rules only (excludes PRD-required checks)")
    put(sm, f"B{r3 + 6}", f'=COUNTIFS({R("O")},"Y",{R("C")},"Existing")')
    put(sm, f"A{r3 + 7}", "Detection rate, Existing rules only (PASS + PARTIAL)", BOLD)
    put(sm, f"B{r3 + 7}", f'=IF(B{r3 + 6}=0,0,(COUNTIFS({R("O")},"Y",{R("C")},"Existing",{R("L")},"PASS")+COUNTIFS({R("O")},"Y",{R("C")},"Existing",{R("L")},"PARTIAL"))/B{r3 + 6})', BOLD, "0.0%")
    put(sm, f"A{r3 + 8}", "False positives (valid input wrongly flagged)", BOLD)
    put(sm, f"B{r3 + 8}", f'=COUNTIF({R("P")},"Y")', BOLD)

    # category breakdown
    r4 = r3 + 11
    cats = sorted({category(r["rule"]) for r in results if r["detect"] and rule_type(r) in ("Existing", "PRD-required")})
    for j, h in enumerate(["Detection by category", "Known invalid", "PASS", "PARTIAL", "Rate (PASS+PARTIAL)"]):
        put(sm, f"{get_column_letter(j + 1)}{r4}", h, HDR_FONT, fill=HDR_FILL)
    for i, c in enumerate(cats, start=r4 + 1):
        put(sm, f"A{i}", c, BOLD)
        put(sm, f"B{i}", f'=COUNTIFS({R("E")},$A{i},{R("O")},"Y")')
        put(sm, f"C{i}", f'=COUNTIFS({R("E")},$A{i},{R("O")},"Y",{R("L")},"PASS")')
        put(sm, f"D{i}", f'=COUNTIFS({R("E")},$A{i},{R("O")},"Y",{R("L")},"PARTIAL")')
        put(sm, f"E{i}", f"=IF(B{i}=0,0,(C{i}+D{i})/B{i})", BODY, "0.0%")
    note_row = r4 + len(cats) + 2
    sm.cell(row=note_row, column=1,
            value="Assumption: the test set is weighted toward tricky inputs (it was built to find gaps), so these rates describe THIS test set only. "
                  "PARTIAL counts as detected because the bad value was flagged, although under the wrong category.").font = BODY
    sm.cell(row=note_row, column=1).alignment = WRAP
    sm.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=6)
    sm.row_dimensions[note_row].height = 45
    sm.column_dimensions["A"].width = 70
    for col in "BCDEF":
        sm.column_dimensions[col].width = 18

    # ---------------------------------------------------------------- Findings
    fd = wb.create_sheet("Findings")
    fh = ["ID", "Severity", "Finding", "Detail", "Evidence (test IDs)", "Tests failing / partial", "Tests passing"]
    fd.append(fh)
    style_header(fd, 1, len(fh))
    by_id = {r["id"]: r for r in results}
    for fid, sev, title, detail, tests in sorted(FINDINGS, key=lambda f: (SEVERITY_ORDER[f[1]], f[0])):
        bad = [t for t in tests if by_id.get(t, {}).get("result") in ("FAIL", "PARTIAL", "GAP")]
        good = [t for t in tests if by_id.get(t, {}).get("result") == "PASS"]
        fd.append([fid, sev, title, detail, ", ".join(tests), ", ".join(bad), ", ".join(good)])
    for row in fd.iter_rows(min_row=2, max_row=fd.max_row):
        for c in row:
            c.font, c.alignment, c.border = BODY, WRAP, BORDER
    for i, w in enumerate([8, 10, 40, 90, 34, 30, 26], start=1):
        fd.column_dimensions[get_column_letter(i)].width = w
    fd.freeze_panes = "A2"
    sev_rng = f"B2:B{fd.max_row}"
    fd.conditional_formatting.add(sev_rng, CellIsRule(operator="equal", formula=['"High"'], fill=PatternFill("solid", bgColor=RED)))
    fd.conditional_formatting.add(sev_rng, CellIsRule(operator="equal", formula=['"Medium"'], fill=PatternFill("solid", bgColor=YELLOW)))
    fd.conditional_formatting.add(sev_rng, CellIsRule(operator="equal", formula=['"Low"'], fill=PatternFill("solid", bgColor=GREEN)))

    wb.move_sheet("Summary", offset=-1)  # README, Summary, Test Cases, Findings
    wb.save(out_path)
    print("written", out_path, "rows:", len(results))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
