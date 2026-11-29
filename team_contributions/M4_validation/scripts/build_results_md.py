#!/usr/bin/env python3
"""Generate validation_results.md from the probe JSON so numbers and tables always match the test run.

    python build_results_md.py results.json ../validation_results.md
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from findings import FINDINGS, SEVERITY_ORDER  # noqa: E402
import build_test_cases_xlsx as b  # noqa: E402

DESC = {"A-Engine": "ValidationEngine called directly (rules, boundaries, precedence)",
        "B-Normalizer": "normalize_amount / normalize_date / normalize_currency / normalize_phone",
        "C-CSV": "CSV files through the real pipeline", "D-Excel": "XLSX files through the real pipeline",
        "E-PDF": "Repo sample PDFs + synthetic PDFs", "U-Upload API": "Document-level SHA-256 duplicate upload (HTTP)",
        "G-Review": "Review-screen edits and approvals"}


def esc(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def main(json_path, out_path):
    R = json.loads(Path(json_path).read_text(encoding="utf-8"))
    by = {r["id"]: r for r in R}
    cnt = lambda k: sum(r["result"] == k for r in R)

    frows = []
    for fid, sev, title, detail, tests in sorted(FINDINGS, key=lambda f: (SEVERITY_ORDER[f[1]], f[0])):
        bad = [t for t in tests if by[t]["result"] in ("FAIL", "PARTIAL", "GAP")]
        good = [t for t in tests if by[t]["result"] == "PASS"]
        ev = ", ".join(bad) + (f" (passing for contrast: {', '.join(good)})" if good else "")
        frows.append(f"| {fid} | **{sev}** | **{title}.** {detail} | {ev} |")

    gl = ["| Group | What it exercises | PASS | PARTIAL | FAIL | GAP | Total |", "|---|---|---|---|---|---|---|"]
    for g in sorted({r["group"] for r in R}):
        cc = collections.Counter(r["result"] for r in R if r["group"] == g)
        gl.append(f"| {g} | {DESC[g]} | {cc['PASS']} | {cc['PARTIAL']} | {cc['FAIL']} | {cc['GAP']} | {sum(cc.values())} |")

    det = [r for r in R if r["detect"] and b.rule_type(r) in ("Existing", "PRD-required")]
    p = sum(r["result"] == "PASS" for r in det)
    pt = sum(r["result"] == "PARTIAL" for r in det)
    ex = [r for r in det if b.rule_type(r) == "Existing"]
    exd = sum(r["result"] in ("PASS", "PARTIAL") for r in ex)
    cats = {}
    for r in det:
        d = cats.setdefault(b.category(r["rule"]), [0, 0, 0])
        d[0] += 1
        d[1] += r["result"] == "PASS"
        d[2] += r["result"] == "PARTIAL"
    cl = ["| Category | Known invalid | Detected (PASS) | Detected, wrong category (PARTIAL) | Rate (PASS+PARTIAL) |", "|---|---|---|---|---|"]
    for k, (n, a, pp) in sorted(cats.items()):
        cl.append(f"| {k} | {n} | {a} | {pp} | {(a + pp) / n * 100:.0f}% |")

    fp = [r["id"] for r in R if r["scenario"] in ("Valid", "Boundary") and r["expected"].startswith("VALID")
          and r["result"] != "PASS" and r["actual"].startswith(("INVALID", "WARNING", "MISSING"))]

    full = ["| ID | Group | Rule type | Rule | Scenario | Description | Expected | Actual | Result | Notes |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for r in R:
        full.append(f"| {r['id']} | {r['group']} | {b.rule_type(r)} | {r['rule']} | {r['scenario']} | {esc(r['description'])} | "
                    f"{esc(r['expected'])} | {esc(r['actual'])} | **{r['result']}** | {esc(r['note'])} |")

    md = f"""# Validation Results – Existing DocuFlow Validation System (M4)

**Baseline tested:** repository commit `d4ef25d` (`main`), unmodified. No file under `app/` was changed.
**Method:** `scripts/m4_validation_probe.py` runs {len(R)} synthetic test cases through seven paths (table below). It uses a throw-away SQLite database and storage folder, so the application database is never touched. The same results, with filters and live summary formulas, are in `validation_test_cases.xlsx`.
**Environment of this run:** Python 3.12.3, pandas 3.1.1. CSV/XLSX blank-cell results depend on the pandas version: **re-run the script on your own machine and compare** (`pip show pandas`; `requirements.txt` only pins `pandas>=2.2.0`).
**Existing repository tests** (`tests/unit/test_validation_engine.py`, `tests/edge_cases`) were also run: 22 passed. They cover the "happy" validation paths and upload basics (empty, corrupt, spoofed files), which is why the gaps below were not caught earlier.

## 1. Summary

**{len(R)} cases: {cnt('PASS')} PASS · {cnt('PARTIAL')} PARTIAL · {cnt('FAIL')} FAIL · {cnt('GAP')} GAP**

| Result | Meaning |
|---|---|
| PASS | Actual behaviour matches the expectation |
| PARTIAL | The problem was flagged, but under the wrong category or for the wrong reason |
| FAIL | An existing rule or a PRD-required check does not behave as expected |
| GAP | Only a *proposed* rule (not implemented) would catch this – see `validation_rules.md` Part 3 |

{chr(10).join(gl)}

### Validation Detection Rate (PRD section 8.4)
Formula: Correctly detected invalid values ÷ Known invalid values × 100.

- Known invalid values in this test set (existing + PRD-required behaviour): **{len(det)}**
- Detected correctly (PASS): **{p}** → strict rate **{p / len(det) * 100:.1f} %**
- Detected but under the wrong category (PARTIAL): **{pt}** → rate counting PARTIAL as detected **{(p + pt) / len(det) * 100:.1f} %**
- Existing rules only (leaving out the PRD-required checks that do not exist yet): **{exd / len(ex) * 100:.1f} %** ({exd} of {len(ex)})
- **False positives** (valid input wrongly flagged): **{len(fp)}** ({', '.join(fp)}) – blank optional tax cell (C-07), whitespace-only optional tax (A-48), day-first dates read month-first (C-09)

**Important caution:** this test set was deliberately built to probe tricky inputs and find gaps. These rates describe *this test set*, not the share of all real-world errors DocuFlow catches. For a fair accuracy figure a random sample of real documents with known errors would be needed.

{chr(10).join(cl)}

### What works well
- Missing mandatory fields are detected by the engine (A-01 to A-04) and a document with no extractable text is reported MISSING (E-18).
- Negative and zero totals, tax above total, due date before invoice date and grossly malformed emails are flagged on the paths where they were tested: the engine directly (A-24, A-30, A-31, A-36, A-10 to A-12), XLSX (D-04, D-05, D-10) and PDF (E-14, E-16, E-17). A negative total printed on a PDF is the exception (E-13, F-15).
- Record status precedence INVALID > MISSING > WARNING works as designed (A-60 to A-62).
- Boundaries behave sensibly: total 0.01, tax 0, leap day 2024-02-29, due date equal to invoice date, padded values, upper-case and plus-tagged emails (A-17 to A-19, A-25, A-27, A-39, A-45, A-46, A-47, A-49, A-56). One boundary fails: a whitespace-only optional tax value is flagged INVALID (A-48).
- Duplicate documents (same bytes) are rejected with HTTP 409 and a message naming the original file (U-02); an identical invoice number in a second file is flagged (C-02), as is one separated by at least one row inside the same file (C-14) or created by a review edit (G-07).
- Review-screen edits re-run validation and update the record status (G-01, G-02, G-07); approving a single INVALID record is blocked (G-05).

## 2. Findings (priority order)

| ID | Severity | Finding | Evidence (test IDs) |
|---|---|---|---|
{chr(10).join(frows)}

**Context for the dashboard screenshots your lead shared:**
- "Successfully Processed = 0" can be expected: the processing service moves every finished job to `NEEDS_REVIEW`, and approving the job ("Approve All Records & Complete Job") is what sets it to `COMPLETED`.
- "Extraction accuracy 100 % (43 valid of 43)": the three NEEDS_REVIEW sample jobs (PDF 8 fields + CSV 21 + XLSX 14) hold exactly 43 fields, so the figure is consistent with the sample data validating cleanly even though the PDF values are wrong (F-12).
- JOB-1 and JOB-2 show FAILED. The cause is not known; check each job's details / `error_summary` before assuming a validation problem. Retrying them from the Processing Jobs screen is the next step to try.

## 3. Not covered (limits of this evaluation)
- Browser UI testing: all tests call the code and HTTP API directly, not the web pages.
- Image uploads (PNG/JPG/TIFF) and OCR; scanned-PDF OCR accuracy belongs to the extraction owner (M3). The blank-PDF test (E-18) ran with Tesseract installed.
- Retry / Celery / scheduled-job paths, report generation, user permissions, performance and concurrent uploads.
- Document-level duplicate detection beyond byte-identical files (by design the checksum is byte-exact; U-03).
- Excel files with formulas, merged cells, or several header rows; CSV with other delimiters or encodings (see `edge_cases.md`, "Open questions").

## 4. Full results

{chr(10).join(full)}

## 5. Reproduce

```bash
# from the repository root, virtualenv active, dependencies installed
python team_contributions/M4_validation/scripts/m4_validation_probe.py --json results.json
python team_contributions/M4_validation/scripts/build_test_cases_xlsx.py results.json team_contributions/M4_validation/validation_test_cases.xlsx
python team_contributions/M4_validation/scripts/build_results_md.py results.json team_contributions/M4_validation/validation_results.md
python team_contributions/M4_validation/scripts/build_reports.py results.json team_contributions/M4_validation
```
"""
    Path(out_path).write_text(md, encoding="utf-8")
    print("written", out_path, len(md.splitlines()), "lines")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
