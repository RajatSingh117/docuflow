#!/usr/bin/env python3
"""
M4 validation probe - reproducible tests of the EXISTING DocuFlow validation system.

Run from the repository root (virtualenv active, dependencies installed):

    python team_contributions/M4_validation/scripts/m4_validation_probe.py
    python team_contributions/M4_validation/scripts/m4_validation_probe.py --json results.json

It never modifies app/ and never touches your application database or storage folder:
a throw-away SQLite database and storage folder are created in a temp directory.

Groups
  A  ValidationEngine.validate_record() called directly (rules, boundaries, precedence)
  B  Normalizers called directly (normalize_amount / normalize_date)
  C  CSV files through the real ProcessingService pipeline
  D  Excel (.xlsx) files through the pipeline
  E  PDF files through the pipeline (repo sample PDFs + synthetic PDFs)
  U  Document-level SHA-256 duplicate upload through the real HTTP API (TestClient)
  G  Human review workflow: field edit re-validation and approvals (ReviewService)

Every case has an EXPECTED outcome (what a correct system should do, based on PRD section 3.6 and
the intent of the implemented rule) and the ACTUAL outcome observed.
  kind EXISTING = behaviour the implemented rules / PRD require
  kind PROPOSED = behaviour only a proposed (not implemented) rule would give
Result: PASS | PARTIAL (flagged, wrong category) | FAIL (EXISTING/PRD gap) | GAP (PROPOSED not implemented)
All data is synthetic.
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

# Throw-away DB and storage BEFORE importing anything from app/.
_TMP = tempfile.mkdtemp(prefix="m4_probe_")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP}/m4_probe.db"
os.environ["STORAGE_DIR"] = f"{_TMP}/storage"

import pandas as pd  # noqa: E402
from app.validators.engine import ValidationEngine  # noqa: E402
from app.extractors.normalizers import normalize_amount, normalize_date, normalize_currency, normalize_phone  # noqa: E402

RESULTS = []
NOT_VALID = {"WARNING", "INVALID", "MISSING"}


def record(case_id, group, kind, rule, field, input_value, description, expected, actual, ok,
           note="", partial=False, scenario=None, detect=False):
    """Store one test result.
    scenario: Valid | Invalid | Boundary (control cases expect VALID, others expect a flag)
    detect:   True if this case counts toward the PRD 8.4 'validation detection rate'
              (an invalid value the system is supposed to flag as a non-VALID record status)."""
    if ok:
        result = "PASS"
    elif partial:
        result = "PARTIAL"
    else:
        result = "FAIL" if kind == "EXISTING" else "GAP"
    RESULTS.append(dict(id=case_id, group=group, kind=kind, rule=rule, field=field,
                        input=str(input_value), description=description, expected=str(expected),
                        actual=str(actual), result=result, note=note,
                        scenario=scenario or "", detect=bool(detect)))


# =========================================================================== Group A
BASE = {
    "invoice_number": "INV-1001", "invoice_date": "2026-04-01", "due_date": "2026-04-30",
    "total_amount": "1250.00", "tax_amount": "125.00", "email": "billing@company.com",
}

# (id, kind, rule, description, overrides (None = delete key), expected-set, scenario)
GROUP_A = [
    ("A-00", "EXISTING", "BASELINE", "Fully valid record", {}, {"VALID"}, "Valid"),
    # required fields
    ("A-01", "EXISTING", "EX-REQ-01", "invoice_number missing", {"invoice_number": None}, {"MISSING"}, "Invalid"),
    ("A-02", "EXISTING", "EX-REQ-01", "invoice_number whitespace only", {"invoice_number": "   "}, {"MISSING"}, "Invalid"),
    ("A-03", "EXISTING", "EX-REQ-02", "total_amount missing", {"total_amount": None}, {"MISSING"}, "Invalid"),
    ("A-04", "EXISTING", "EX-REQ-03", "invoice_date missing", {"invoice_date": None}, {"MISSING"}, "Invalid"),
    ("A-05", "EXISTING", "EX-RNG-01", "total_amount numeric 0 (int)", {"total_amount": 0, "tax_amount": None}, {"INVALID", "MISSING"}, "Boundary"),
    # email
    ("A-10", "EXISTING", "EX-FMT-01", "email 'not-an-email'", {"email": "not-an-email"}, {"INVALID"}, "Invalid"),
    ("A-11", "EXISTING", "EX-FMT-01", "email with space 'a b@c.com'", {"email": "a b@c.com"}, {"INVALID"}, "Invalid"),
    ("A-12", "EXISTING", "EX-FMT-01", "email without domain dot 'a@b'", {"email": "a@b"}, {"INVALID"}, "Invalid"),
    ("A-13", "EXISTING", "EX-FMT-01", "email consecutive dots 'a@b..com'", {"email": "a@b..com"}, {"INVALID"}, "Invalid"),
    ("A-14", "EXISTING", "EX-FMT-01", "email leading dot '.a@b.com'", {"email": ".a@b.com"}, {"INVALID"}, "Invalid"),
    ("A-15", "EXISTING", "EX-FMT-01", "email hyphen-leading domain 'a@-b.com'", {"email": "a@-b.com"}, {"INVALID"}, "Invalid"),
    ("A-16", "EXISTING", "EX-FMT-01", "email 1-char TLD 'a@b.c'", {"email": "a@b.c"}, {"INVALID"}, "Invalid"),
    ("A-17", "EXISTING", "EX-FMT-01", "email upper-case 'BILLING@COMPANY.COM'", {"email": "BILLING@COMPANY.COM"}, {"VALID"}, "Valid"),
    ("A-18", "EXISTING", "EX-FMT-01", "email plus-tag 'a+tag@company.com'", {"email": "a+tag@company.com"}, {"VALID"}, "Valid"),
    ("A-19", "EXISTING", "EX-FMT-01", "email with surrounding spaces ' a@b.com '", {"email": " a@b.com "}, {"VALID"}, "Boundary"),
    # dates
    ("A-20", "EXISTING", "EX-FMT-02", "invoice_date non-ISO '10/05/2026'", {"invoice_date": "10/05/2026"}, {"WARNING"}, "Invalid"),
    ("A-21", "EXISTING", "EX-FMT-02", "due_date text 'tomorrow'", {"due_date": "tomorrow"}, {"WARNING", "INVALID"}, "Invalid"),
    ("A-22", "EXISTING", "EX-FMT-02", "invoice_date impossible '2026-02-30'", {"invoice_date": "2026-02-30"}, {"INVALID"}, "Invalid"),
    ("A-23", "EXISTING", "EX-FMT-02", "invoice_date impossible '2026-13-45'", {"invoice_date": "2026-13-45"}, {"INVALID"}, "Invalid"),
    ("A-24", "EXISTING", "EX-CON-02", "due_date before invoice_date", {"due_date": "2026-03-01"}, {"INVALID"}, "Invalid"),
    ("A-25", "EXISTING", "EX-CON-02", "due_date equals invoice_date (boundary)", {"due_date": "2026-04-01"}, {"VALID"}, "Boundary"),
    ("A-26", "EXISTING", "EX-CON-02", "due_date impossible '2026-02-30'", {"due_date": "2026-02-30"}, {"INVALID"}, "Invalid"),
    ("A-27", "EXISTING", "EX-FMT-02", "leap day '2024-02-29' (valid)", {"invoice_date": "2024-02-29", "due_date": None}, {"VALID"}, "Boundary"),
    ("A-28", "EXISTING", "EX-FMT-02", "non-leap '2026-02-29' (impossible)", {"invoice_date": "2026-02-29", "due_date": None}, {"INVALID"}, "Invalid"),
    ("A-29", "EXISTING", "EX-FMT-02", "ISO timestamp '2026-04-01T10:00:00'", {"invoice_date": "2026-04-01T10:00:00", "due_date": None}, {"VALID", "WARNING"}, "Boundary"),
    # amounts
    ("A-30", "EXISTING", "EX-RNG-01", "total_amount negative '-50'", {"total_amount": "-50", "tax_amount": None}, {"INVALID"}, "Invalid"),
    ("A-31", "EXISTING", "EX-RNG-01", "total_amount zero '0.00'", {"total_amount": "0.00", "tax_amount": None}, {"INVALID"}, "Invalid"),
    ("A-32", "EXISTING", "EX-FMT-03", "total_amount text 'abc'", {"total_amount": "abc"}, {"INVALID"}, "Invalid"),
    ("A-33", "EXISTING", "EX-FMT-03", "total_amount text 'nan'", {"total_amount": "nan"}, {"INVALID"}, "Invalid"),
    ("A-34", "EXISTING", "EX-FMT-04", "tax_amount negative '-5'", {"tax_amount": "-5"}, {"INVALID"}, "Invalid"),
    ("A-35", "EXISTING", "EX-FMT-04", "tax_amount text 'abc'", {"tax_amount": "abc"}, {"INVALID"}, "Invalid"),
    ("A-36", "EXISTING", "EX-CON-01", "tax_amount greater than total", {"tax_amount": "5000"}, {"INVALID"}, "Invalid"),
    ("A-37", "EXISTING", "EX-FMT-03", "total_amount accounting-negative '(50.00)'", {"total_amount": "(50.00)", "tax_amount": None}, {"INVALID"}, "Invalid"),
    ("A-38", "EXISTING", "EX-CON-01", "negative total with valid tax: cascading second error?", {"total_amount": "-50"}, {"INVALID"}, "Invalid"),
    ("A-39", "EXISTING", "EX-RNG-01", "total_amount lower boundary '0.01'", {"total_amount": "0.01", "tax_amount": None}, {"VALID"}, "Boundary"),
    ("A-45", "EXISTING", "EX-FMT-04", "tax_amount zero '0' (boundary)", {"tax_amount": "0"}, {"VALID"}, "Boundary"),
    ("A-46", "EXISTING", "EX-FMT-03", "total_amount float 1250.0 (numeric type)", {"total_amount": 1250.0}, {"VALID"}, "Valid"),
    ("A-47", "EXISTING", "EX-FMT-03", "total_amount '$ 1,250.00 USD' (symbols/text)", {"total_amount": "$ 1,250.00 USD"}, {"VALID"}, "Valid"),
    ("A-48", "EXISTING", "EX-FMT-04", "blank optional tax_amount '  ' (spaces only)", {"tax_amount": "  "}, {"VALID"}, "Boundary"),
    ("A-49", "EXISTING", "EX-FMT-02", "date with surrounding spaces ' 2026-04-01 '", {"invoice_date": " 2026-04-01 ", "due_date": None}, {"VALID"}, "Boundary"),
    # PRD-required checks with no implementation
    ("A-40", "EXISTING", "PRD-PHONE", "phone 'abc' (PRD 3.6 requires phone validation)", {"phone": "abc"}, NOT_VALID, "Invalid"),
    ("A-41", "EXISTING", "PRD-INVNO", "invoice_number placeholder 'N/A'", {"invoice_number": "N/A"}, NOT_VALID, "Invalid"),
    ("A-42", "EXISTING", "PRD-INVNO", "invoice_number 5000 characters", {"invoice_number": "X" * 5000}, NOT_VALID, "Invalid"),
    ("A-43", "EXISTING", "PRD-INVNO", "invoice_number '<script>alert(1)</script>'", {"invoice_number": "<script>alert(1)</script>"}, NOT_VALID, "Invalid"),
    ("A-44", "EXISTING", "PRD-CURR", "currency 'XYZ' (not an ISO code)", {"currency": "XYZ"}, NOT_VALID, "Invalid"),
    ("A-55", "EXISTING", "PRD-INVNO", "invoice_number SQL-like \"INV'; DROP TABLE documents;--\"", {"invoice_number": "INV'; DROP TABLE documents;--"}, NOT_VALID, "Invalid"),
    ("A-56", "EXISTING", "PRD-INVNO", "invoice_number padded '  INV-1001  ' (trim)", {"invoice_number": "  INV-1001  "}, {"VALID"}, "Boundary"),
    # status precedence
    ("A-60", "EXISTING", "EX-AGG-01", "INVALID + MISSING + WARNING together -> INVALID wins", {"invoice_number": None, "email": "bad", "due_date": "tomorrow"}, {"INVALID"}, "Invalid"),
    ("A-61", "EXISTING", "EX-AGG-01", "MISSING + WARNING together -> MISSING wins", {"invoice_number": None, "due_date": "tomorrow"}, {"MISSING"}, "Invalid"),
    ("A-62", "EXISTING", "EX-AGG-01", "WARNING only -> WARNING", {"due_date": "tomorrow"}, {"WARNING", "INVALID"}, "Invalid"),
    # proposed (not implemented) rules
    ("A-50", "PROPOSED", "PR-DATE-02", "invoice_date far future '2099-12-31'", {"invoice_date": "2099-12-31", "due_date": None}, {"WARNING", "INVALID"}, "Invalid"),
    ("A-51", "PROPOSED", "PR-DATE-02", "invoice_date implausibly old '1900-01-01'", {"invoice_date": "1900-01-01", "due_date": None}, {"WARNING", "INVALID"}, "Invalid"),
    ("A-52", "PROPOSED", "PR-AMT-01", "total_amount 999999999999", {"total_amount": "999999999999"}, {"WARNING", "INVALID"}, "Boundary"),
    ("A-53", "PROPOSED", "PR-AMT-02", "tax_amount equals total_amount", {"tax_amount": "1250.00"}, {"WARNING", "INVALID"}, "Boundary"),
    ("A-54", "PROPOSED", "PR-AMT-04", "total_amount 3 decimal places '10.999'", {"total_amount": "10.999", "tax_amount": None}, {"WARNING", "INVALID"}, "Invalid"),
    ("A-57", "PROPOSED", "PR-FMT-01", "email local part of 100 characters", {"email": "a" * 100 + "@company.com"}, {"INVALID"}, "Boundary"),
    ("A-58", "PROPOSED", "PR-ID-01", "invoice_number with emoji 'INV-😀'", {"invoice_number": "INV-😀"}, {"WARNING", "INVALID"}, "Invalid"),
    ("A-59", "PROPOSED", "PR-ID-02", "invoice_number without any digit 'Acme' (word, not an ID)", {"invoice_number": "Acme"}, {"WARNING", "INVALID"}, "Invalid"),
]


def run_group_a():
    eng = ValidationEngine()  # no DB -> duplicate rule inactive
    for cid, kind, rule, desc, ov, expected, scen in GROUP_A:
        rec = dict(BASE)
        for k, v in ov.items():
            if v is None:
                rec.pop(k, None)
            else:
                rec[k] = v
        outcomes = eng.validate_record(rec)
        actual = eng.compute_record_status(outcomes).value
        hits = "; ".join(sorted({f"{o['field_name']}:{o['rule']}:{o['status']}" for o in outcomes if o["status"] != "VALID"}))
        changed = {k: v for k, v in ov.items() if v is not None} or {"(none)": "baseline"}
        field = ", ".join(changed.keys()) if len(changed) < 3 else "multiple"
        inp = ", ".join(f"{k}={str(v)[:40]!r}" for k, v in changed.items())
        record(cid, "A-Engine", kind, rule, field, inp, desc, "/".join(sorted(expected)), actual,
               actual in expected, hits, scenario=scen,
               detect=(kind == "EXISTING" and "VALID" not in expected))


# =========================================================================== Group B
GROUP_B = [
    ("B-01", "NORM-AMT", "total_amount", "$1,250.50", "normalize_amount: currency symbol + thousands", lambda: normalize_amount("$1,250.50"), {1250.5}),
    ("B-02", "NORM-AMT", "total_amount", "1.250,50", "normalize_amount: European format", lambda: normalize_amount("1.250,50"), {1250.5}),
    ("B-03", "NORM-AMT", "total_amount", "(50.00)", "normalize_amount: accounting negative", lambda: normalize_amount("(50.00)"), {-50.0, None}),
    ("B-04", "NORM-AMT", "total_amount", "1e5", "normalize_amount: scientific notation", lambda: normalize_amount("1e5"), {100000.0, None}),
    ("B-05", "NORM-AMT", "total_amount", "5,5,5", "normalize_amount: malformed grouping", lambda: normalize_amount("5,5,5"), {None}),
    ("B-06", "NORM-AMT", "total_amount", "abc", "normalize_amount: letters only", lambda: normalize_amount("abc"), {None}),
    ("B-07", "NORM-DATE", "invoice_date", "31/12/2026", "normalize_date: unambiguous dd/mm/yyyy", lambda: normalize_date("31/12/2026"), {"2026-12-31"}),
    ("B-08", "NORM-DATE", "invoice_date", "garbage", "normalize_date: garbage left unchanged so validator can flag it", lambda: normalize_date("garbage"), {"garbage"}),
    ("B-09", "NORM-DATE", "invoice_date", "1/2/3", "normalize_date: must not be silently guessed", lambda: normalize_date("1/2/3"), {"1/2/3", None}),
    ("B-10", "NORM-DATE", "invoice_date", "2026-02-30", "normalize_date: impossible date must not pass through as a date", lambda: normalize_date("2026-02-30"), {None}),
    ("B-11", "NORM-AMT", "total_amount", "1,250", "normalize_amount: comma with 3 digits = thousands (en-US)", lambda: normalize_amount("1,250"), {1250.0}),
    ("B-12", "NORM-AMT", "total_amount", "1,25", "normalize_amount: comma with 2 digits = decimal (EU)", lambda: normalize_amount("1,25"), {1.25}),
    ("B-13", "NORM-AMT", "total_amount", "USD 12 345.50", "normalize_amount: code prefix + space grouping", lambda: normalize_amount("USD 12 345.50"), {12345.5}),
    ("B-14", "NORM-AMT", "total_amount", "12.345.678,90", "normalize_amount: multi-group European", lambda: normalize_amount("12.345.678,90"), {12345678.9}),
    ("B-15", "NORM-DATE", "invoice_date", "20260401", "normalize_date: compact YYYYMMDD", lambda: normalize_date("20260401"), {"2026-04-01"}),
    ("B-16", "PRD-CURR", "currency", "XYZ", "normalize_currency: unknown code must not silently become USD", lambda: normalize_currency("XYZ"), {None, "XYZ"}),
    ("B-17", "PRD-PHONE", "phone", "abc", "normalize_phone: non-numeric text must not be kept as a phone number", lambda: normalize_phone("abc"), {None}),
]


def run_group_b():
    for cid, rule, field, inp, desc, fn, expected in GROUP_B:
        actual = fn()
        kind, rule = ("PROPOSED", "PR-DATE-04") if cid == "B-09" else ("EXISTING", rule)
        record(cid, "B-Normalizer", kind, rule, field, inp, desc,
               " or ".join(repr(e) for e in sorted(expected, key=repr)), repr(actual), actual in expected,
               scenario="Invalid" if cid in ("B-03", "B-04", "B-05", "B-09", "B-10", "B-16", "B-17") else "Valid")


# =========================================================================== pipeline helper
class Pipe:
    """Runs files through the real ProcessingService using a throw-away database."""

    TYPE_MAP = {"csv": "csv", "xlsx": "excel", "pdf": "pdf_digital"}  # mirrors app/api/processing.py 'auto'

    def __init__(self):
        from app.database import Base, engine, SessionLocal
        import app.models  # noqa: F401
        from app.models.user import User, UserRole
        Base.metadata.create_all(bind=engine)
        self.db = SessionLocal()
        self.user = User(name="M4 Tester", email="m4@example.test", password_hash="x",
                         role=UserRole.ADMIN, is_active=True)
        self.db.add(self.user)
        self.db.commit()
        self.n = 0

    def reset(self):
        """Fresh empty database so results of one group cannot contaminate the next."""
        from app.database import Base, engine, SessionLocal
        from app.models.user import User, UserRole
        self.db.close()
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        self.db = SessionLocal()
        self.user = User(name="M4 Tester", email="m4@example.test", password_hash="x",
                         role=UserRole.ADMIN, is_active=True)
        self.db.add(self.user)
        self.db.commit()

    def run_file(self, path, ftype, name=None):
        from app.models.document import Document
        from app.models.job import ProcessingJob
        from app.models.extraction import ExtractedRecord, ExtractedField
        from app.models.validation import ValidationResult
        from app.services.processing_service import ProcessingService
        self.n += 1
        data = Path(path).read_bytes()
        doc = Document(uploaded_by=self.user.id, original_filename=name or Path(path).name,
                       stored_filename=f"stored_{self.n}", file_type=ftype, file_size=len(data),
                       checksum=hashlib.sha256(data).hexdigest(), storage_reference=str(path))
        self.db.add(doc)
        self.db.commit()
        job = ProcessingJob(document_id=doc.id, created_by=self.user.id,
                            processing_type=self.TYPE_MAP[ftype])
        self.db.add(job)
        self.db.commit()
        job = ProcessingService(self.db).execute_job(job.id)
        out = []
        for r in self.db.query(ExtractedRecord).filter_by(processing_job_id=job.id).order_by(ExtractedRecord.record_number):
            vr = [f"{v.field_name}:{v.validation_rule}:{v.status}" for v in
                  self.db.query(ValidationResult).filter_by(extracted_record_id=r.id) if v.status != "VALID"]
            fields = {f.field_name: f for f in self.db.query(ExtractedField).filter_by(extracted_record_id=r.id)}
            out.append(dict(id=r.id, num=r.record_number, status=r.validation_status.value,
                            data=r.extracted_data or {}, outcomes=vr,
                            fstat={k: v.validation_status.value for k, v in fields.items()},
                            fids={k: v.id for k, v in fields.items()}))
        return job, out

    def csv(self, name, text):
        p = Path(_TMP) / f"{self.n + 1}_{name}"
        p.write_text(text, encoding="utf-8")
        return self.run_file(p, "csv", name)


HDR = "invoice_number,invoice_date,due_date,email,total_amount,tax_amount\n"


# =========================================================================== Group C (CSV)
def run_group_c(pipe):
    G = "C-CSV"
    ok_row = "INV-C-1,2026-04-01,2026-04-30,billing@company.com,1250.00,125.00\n"

    _, r = pipe.csv("c01.csv", HDR + ok_row)
    record("C-01", G, "EXISTING", "BASELINE", "all", "clean row", "CSV pipeline: clean row", "VALID",
           r[0]["status"], r[0]["status"] == "VALID", scenario="Valid")

    _, r = pipe.csv("c02.csv", HDR + ok_row.replace("2026-04-01", "2026-05-01").replace("2026-04-30", "2026-05-30"))
    record("C-02", G, "EXISTING", "EX-DUP-01", "invoice_number", "'INV-C-1' already stored from c01.csv",
           "Same invoice_number in a second file (exact match)", "WARNING", r[0]["status"],
           r[0]["status"] == "WARNING", "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    _, r = pipe.csv("c03.csv", HDR + "INV-C-3,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n"
                                     "INV-C-3,2026-04-02,2026-05-02,a@b.com,200.00,20.00\n")
    record("C-03", G, "EXISTING", "EX-DUP-01", "invoice_number", "row1 and row2 both 'INV-C-3'",
           "Same invoice_number twice in ONE file (row 2)", "WARNING", r[1]["status"],
           r[1]["status"] == "WARNING", f"row1={r[0]['status']} row2={r[1]['status']}", scenario="Invalid", detect=True)

    _, r = pipe.csv("c04.csv", HDR + ok_row.replace("INV-C-1", "inv-c-1").replace("2026-04-01", "2026-06-01").replace("2026-04-30", "2026-06-30"))
    record("C-04", G, "EXISTING", "EX-DUP-01", "invoice_number", "'inv-c-1' vs stored 'INV-C-1'",
           "Duplicate invoice_number differing only by letter case", "WARNING", r[0]["status"],
           r[0]["status"] == "WARNING", scenario="Invalid", detect=True)

    _, r = pipe.csv("c14.csv", HDR + "INV-C-20,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n"
                                     "INV-C-21,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n"
                                     "INV-C-20,2026-04-02,2026-05-02,a@b.com,200.00,20.00\n")
    record("C-14", G, "EXISTING", "EX-DUP-01", "invoice_number", "'INV-C-20' on rows 1 and 3 (one row apart)",
           "Same invoice_number twice in one file but NOT on adjacent rows (row 3)", "WARNING", r[2]["status"],
           r[2]["status"] == "WARNING", "rows=%s (only the immediately preceding row is invisible to the check)" % [x["status"] for x in r],
           scenario="Invalid", detect=True)

    _, r = pipe.csv("c05.csv", HDR + "INV-C-5,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n"
                                     ",2026-04-01,2026-04-30,a@b.com,100.00,10.00\n")
    record("C-05", G, "EXISTING", "EX-REQ-01", "invoice_number", "blank cell (row 2)",
           "Blank invoice_number cell in CSV", "MISSING", r[1]["status"], r[1]["status"] == "MISSING",
           "stored invoice_number=%r" % (r[1]["data"].get("invoice_number"),), scenario="Invalid", detect=True)

    _, r = pipe.csv("c06.csv", HDR + "INV-C-6,2026-04-01,2026-04-30,a@b.com,,10.00\n"
                                     "INV-C-7,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n")
    record("C-06", G, "EXISTING", "EX-REQ-02", "total_amount", "blank cell (row 1)",
           "Blank total_amount cell in CSV", "MISSING", r[0]["status"], r[0]["status"] == "MISSING",
           "; ".join(r[0]["outcomes"]), partial=r[0]["status"] == "INVALID", scenario="Invalid", detect=True)

    _, r = pipe.csv("c07.csv", HDR + "INV-C-8,2026-04-01,2026-04-30,a@b.com,100.00,\n"
                                     "INV-C-9,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n")
    record("C-07", G, "EXISTING", "EX-FMT-04", "tax_amount", "blank OPTIONAL cell (row 1)",
           "Blank OPTIONAL tax_amount cell must not be an error", "VALID", r[0]["status"],
           r[0]["status"] == "VALID", "; ".join(r[0]["outcomes"]), scenario="Boundary")

    job, r = pipe.csv("c08.csv", HDR)
    record("C-08", G, "PROPOSED", "PR-FILE-01", "file", "headers only, zero data rows",
           "CSV with headers but zero data rows", "0 records (or job flagged)",
           f"{len(r)} record(s); job={job.status.value}", len(r) == 0 or job.status.value == "FAILED",
           "data=%r" % (r[0]["data"] if r else None,), scenario="Invalid")

    _, r = pipe.csv("c09.csv", HDR + "INV-C-10,10/06/2026,15/06/2026,a@b.com,100.00,10.00\n")
    record("C-09", G, "EXISTING", "NORM-DATE", "invoice_date, due_date", "10/06/2026 then 15/06/2026 (dd/mm/yyyy)",
           "Day-first dates read month-first -> false INVALID", "VALID/WARNING", r[0]["status"],
           r[0]["status"] in ("VALID", "WARNING"),
           "stored invoice_date=%s due_date=%s; %s" % (r[0]["data"].get("invoice_date"), r[0]["data"].get("due_date"),
                                                      "; ".join(r[0]["outcomes"])), scenario="Valid")

    _, r = pipe.csv("c10.csv", HDR + "INV-C-11,2026-05-15,2026-05-01,a@b.com,100.00,10.00\n")
    record("C-10", G, "EXISTING", "EX-FLD-01", "due_date", "due 2026-05-01 before invoice 2026-05-15",
           "Stored FIELD status of due_date when consistency rule fails", "INVALID",
           r[0]["fstat"].get("due_date"), r[0]["fstat"].get("due_date") == "INVALID",
           "record status=%s (PRD: each field carries a validation state)" % r[0]["status"], scenario="Invalid")

    _, r = pipe.csv("c11.csv", HDR + "INV-C-12,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n"
                                     "INV-C-13,,2026-04-30,a@b.com,100.00,10.00\n")
    record("C-11", G, "EXISTING", "EX-REQ-03", "invoice_date", "blank cell (row 2)",
           "Blank invoice_date cell in CSV", "MISSING", r[1]["status"], r[1]["status"] == "MISSING",
           "stored invoice_date=%r; %s" % (r[1]["data"].get("invoice_date"), "; ".join(r[1]["outcomes"])),
           partial=r[1]["status"] in ("WARNING", "INVALID"), scenario="Invalid", detect=True)

    _, r = pipe.csv("c13.csv", HDR + "INV-C-14,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n"
                                     ",2026-04-01,2026-04-30,a@b.com,100.00,10.00\n")
    record("C-13", G, "EXISTING", "EX-REQ-01", "invoice_number", "second blank invoice_number cell (after C-05)",
           "Every blank invoice_number is stored as the same text 'nan': later blanks collide as 'duplicates'",
           "MISSING", r[1]["status"], r[1]["status"] == "MISSING", "; ".join(r[1]["outcomes"]),
           partial=r[1]["status"] == "WARNING", scenario="Invalid", detect=True)

    job, r = pipe.csv("c12.csv", "foo,bar\n1,2\n")
    record("C-12", G, "EXISTING", "EX-REQ-01", "file", "unknown column names only",
           "CSV with no recognised columns", "MISSING", r[0]["status"] if r else "no records",
           bool(r) and r[0]["status"] == "MISSING", "; ".join(r[0]["outcomes"]) if r else "", scenario="Invalid", detect=True)


# =========================================================================== Group D (Excel)
def make_xlsx(path, sheets):
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(row)
    wb.save(path)


XH = ["invoice_number", "invoice_date", "due_date", "email", "total_amount", "tax_amount"]


def run_group_d(pipe):
    pipe.reset()
    G = "D-Excel"

    def xrun(name, sheets):
        p = Path(_TMP) / f"{pipe.n + 1}_{name}"
        make_xlsx(p, sheets)
        return pipe.run_file(p, "xlsx", name)

    _, r = xrun("d01.xlsx", {"S": [XH, ["INV-D-1", datetime(2026, 4, 1), datetime(2026, 4, 30), "a@b.com", 100.0, 10.0]]})
    record("D-01", G, "EXISTING", "BASELINE", "all", "real Excel date cells + numeric cells",
           "XLSX pipeline: clean row with true date/number cells", "VALID", r[0]["status"],
           r[0]["status"] == "VALID", "stored dates=%s/%s" % (r[0]["data"].get("invoice_date"), r[0]["data"].get("due_date")),
           scenario="Valid")

    _, r = xrun("d02.xlsx", {"S": [XH, ["INV-D-2", "2026-04-01", "2026-04-30", "a@b.com", 100.0, 10.0],
                                    [None, "2026-04-01", "2026-04-30", "a@b.com", 100.0, 10.0]]})
    record("D-02", G, "EXISTING", "EX-REQ-01", "invoice_number", "blank cell (row 2)",
           "Blank invoice_number cell in XLSX", "MISSING", r[1]["status"], r[1]["status"] == "MISSING",
           "stored invoice_number=%r" % (r[1]["data"].get("invoice_number"),), scenario="Invalid", detect=True)

    _, r = xrun("d03.xlsx", {"S": [XH, ["INV-D-3", "2026-04-01", "2026-04-30", "a@b.com", None, 10.0],
                                    ["INV-D-4", "2026-04-01", "2026-04-30", "a@b.com", 100.0, 10.0]]})
    record("D-03", G, "EXISTING", "EX-REQ-02", "total_amount", "blank cell (row 1)",
           "Blank total_amount cell in XLSX", "MISSING", r[0]["status"], r[0]["status"] == "MISSING",
           "; ".join(r[0]["outcomes"]), partial=r[0]["status"] == "INVALID", scenario="Invalid", detect=True)

    _, r = xrun("d04.xlsx", {"S": [XH, ["INV-D-5", "2026-04-01", "2026-04-30", "a@b.com", "abc", 10.0]]})
    record("D-04", G, "EXISTING", "EX-FMT-03", "total_amount", "text 'abc' in amount cell",
           "Text in numeric column (XLSX)", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    _, r = xrun("d05.xlsx", {"S": [XH, ["INV-D-6", "2026-04-01", "2026-04-30", "a@b.com", -100.0, None]]})
    record("D-05", G, "EXISTING", "EX-RNG-01", "total_amount", "-100.0 numeric cell",
           "Negative numeric total (XLSX)", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    _, r = xrun("d06.xlsx", {"S": [XH, ["INV-D-7", "2026-04-01", "2026-04-30", "a@b.com", 100.0, 10.0],
                                    ["INV-D-7", "2026-04-02", "2026-05-02", "a@b.com", 200.0, 20.0]]})
    record("D-06", G, "EXISTING", "EX-DUP-01", "invoice_number", "'INV-D-7' twice in one sheet",
           "Duplicate invoice_number inside one XLSX sheet (row 2)", "WARNING", r[1]["status"],
           r[1]["status"] == "WARNING", f"row1={r[0]['status']} row2={r[1]['status']}", scenario="Invalid", detect=True)

    _, r = xrun("d07.xlsx", {"S1": [XH, ["INV-D-8", "2026-04-01", "2026-04-30", "a@b.com", 100.0, 10.0]],
                             "S2": [XH, ["INV-D-8", "2026-04-02", "2026-05-02", "a@b.com", 200.0, 20.0]]})
    dup = [x for x in r if x["data"].get("invoice_number") == "INV-D-8"]
    record("D-07", G, "EXISTING", "EX-DUP-01", "invoice_number", "'INV-D-8' on two sheets of one workbook",
           "Duplicate invoice_number across two sheets (second record)", "WARNING", dup[-1]["status"],
           dup[-1]["status"] == "WARNING", f"records={[x['status'] for x in dup]}", scenario="Invalid", detect=True)

    _, r = xrun("d08.xlsx", {"S": [XH, ["INV-D-9", "2026-02-30", "2026-03-30", "a@b.com", 100.0, 10.0]]})
    record("D-08", G, "EXISTING", "EX-FMT-02", "invoice_date", "text '2026-02-30' in date cell",
           "Impossible calendar date (XLSX)", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    job, r = xrun("d09.xlsx", {"S": [XH]})
    record("D-09", G, "PROPOSED", "PR-FILE-01", "file", "header row only",
           "XLSX with headers but zero data rows", "0 records (or job flagged)",
           f"{len(r)} record(s); job={job.status.value}", len(r) == 0 or job.status.value == "FAILED",
           "data=%r" % (r[0]["data"] if r else None,), scenario="Invalid")

    _, r = xrun("d10.xlsx", {"S": [XH, ["INV-D-10", "2026-04-01", "2026-04-30", "not-an-email", 100.0, 10.0]]})
    record("D-10", G, "EXISTING", "EX-FMT-01", "email", "'not-an-email'",
           "Malformed email (XLSX)", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)


# =========================================================================== Group E (PDF)
def make_pdf(path, lines):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(path))
    y = 800
    for line in lines:
        c.drawString(60, y, line)
        y -= 20
    c.showPage()
    c.save()


def run_group_e(pipe):
    pipe.reset()
    G = "E-PDF"
    s1 = REPO_ROOT / "samples/pdfs/sample_invoice_1.pdf"
    s2 = REPO_ROOT / "samples/pdfs/sample_invoice_2.pdf"
    if s1.exists():
        _, r = pipe.run_file(s1, "pdf", "sample_invoice_1.pdf")
        d = r[0]["data"]
        record("E-01", G, "EXISTING", "PIPE-EXTRACT", "invoice_number", "sample_invoice_1.pdf: 'Invoice Number: INV-2026-0042'",
               "Repo sample PDF 1: extracted invoice number vs the number printed on the document",
               "INV-2026-0042", d.get("invoice_number"), d.get("invoice_number") == "INV-2026-0042",
               f"record status={r[0]['status']} (validation checks form, not truth)", scenario="Invalid")
        record("E-02", G, "EXISTING", "PIPE-EXTRACT", "total_amount", "sample_invoice_1.pdf: 'Total Amount: $8,305.00 USD'",
               "Repo sample PDF 1: extracted total vs 'Total Amount' printed on the document",
               "8305.00", d.get("total_amount"), d.get("total_amount") == "8305.00",
               "7550.00 is the Subtotal line", scenario="Invalid")
    if s2.exists():
        _, r = pipe.run_file(s2, "pdf", "sample_invoice_2.pdf")
        d = r[0]["data"]
        record("E-03", G, "EXISTING", "PIPE-EXTRACT", "invoice_number", "sample_invoice_2.pdf: 'Invoice Number: GL-88491-A'",
               "Repo sample PDF 2: extracted invoice number vs printed", "GL-88491-A", d.get("invoice_number"),
               d.get("invoice_number") == "GL-88491-A", f"record status={r[0]['status']}", scenario="Invalid")
        record("E-04", G, "EXISTING", "PIPE-EXTRACT", "total_amount", "sample_invoice_2.pdf: 'Total Amount: $4,400.00 USD'",
               "Repo sample PDF 2: extracted total vs printed", "4400.00", d.get("total_amount"),
               d.get("total_amount") == "4400.00", scenario="Valid")
        record("E-05", G, "EXISTING", "PIPE-EXTRACT", "company_name", "sample_invoice_2.pdf: 'Customer: Apex Enterprises'",
               "Repo sample PDF 2: extracted customer name vs printed", "Apex Enterprises", d.get("company_name"),
               d.get("company_name") == "Apex Enterprises", scenario="Valid")

    def prun(name, lines):
        p = Path(_TMP) / f"{pipe.n + 1}_{name}"
        make_pdf(p, lines)
        return pipe.run_file(p, "pdf", name)

    base = ["Invoice No: INV-5001", "Invoice Date: 2026-04-01", "Due Date: 2026-04-30",
            "Tax Amount: $10.00", "Total Amount: $110.00"]
    _, r = prun("e10.pdf", base)
    d = r[0]["data"]
    record("E-10", G, "EXISTING", "BASELINE", "all", "label-first layout: 'Invoice No: INV-5001' ...",
           "Synthetic PDF, clean layout without a title line", "VALID, invoice_number=INV-5001, total=110.00",
           f"{r[0]['status']}, invoice_number={d.get('invoice_number')}, total={d.get('total_amount')}",
           r[0]["status"] == "VALID" and d.get("invoice_number") == "INV-5001" and d.get("total_amount") == "110.00",
           scenario="Valid")

    _, r = prun("e11.pdf", ["INVOICE"] + base)
    d = r[0]["data"]
    record("E-11", G, "EXISTING", "PIPE-EXTRACT", "invoice_number", "title line 'INVOICE' above 'Invoice No: INV-5001'",
           "Synthetic PDF with a title line: which text becomes the invoice number?", "INV-5001",
           d.get("invoice_number"), d.get("invoice_number") == "INV-5001",
           f"record status={r[0]['status']}", scenario="Invalid")

    _, r = prun("e12.pdf", ["Invoice No: INV-5002", "Invoice Date: 2026-04-01", "Subtotal: $100.00",
                            "Tax Amount: $10.00", "Total: $110.00"])
    d = r[0]["data"]
    record("E-12", G, "EXISTING", "PIPE-EXTRACT", "total_amount", "'Subtotal: $100.00' above 'Total: $110.00'",
           "Synthetic PDF with a Subtotal line before Total", "110.00", d.get("total_amount"),
           d.get("total_amount") == "110.00", f"record status={r[0]['status']}", scenario="Invalid")

    _, r = prun("e13.pdf", ["Invoice No: INV-5003", "Invoice Date: 2026-04-01", "Total Amount: -$500.00"])
    record("E-13", G, "EXISTING", "EX-RNG-01", "total_amount", "'Total Amount: -$500.00'",
           "Negative total printed on the PDF (should be flagged as a negative amount)", "INVALID",
           r[0]["status"] + f" (extracted total={r[0]['data'].get('total_amount')})",
           r[0]["status"] == "INVALID", "the minus sign stops the extractor, so the amount is dropped and reported as MISSING; "
           + "; ".join(r[0]["outcomes"]), partial=r[0]["status"] in ("MISSING", "WARNING"),
           scenario="Invalid", detect=True)

    _, r = prun("e14.pdf", ["Invoice No: INV-5004", "Invoice Date: 2026-04-01", "Total Amount: $0.00"])
    record("E-14", G, "EXISTING", "EX-RNG-01", "total_amount", "'Total Amount: $0.00'",
           "Zero total printed on the PDF", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    _, r = prun("e15.pdf", ["Invoice No: INV-5005", "Invoice Date: 2026-02-30", "Total Amount: $100.00"])
    record("E-15", G, "EXISTING", "EX-FMT-02", "invoice_date", "'Invoice Date: 2026-02-30'",
           "Impossible invoice date printed on the PDF", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "stored invoice_date=%r" % (r[0]["data"].get("invoice_date"),), scenario="Invalid", detect=True)

    _, r = prun("e16.pdf", ["Invoice No: INV-5006", "Invoice Date: 2026-04-01", "Tax Amount: $500.00", "Total Amount: $100.00"])
    record("E-16", G, "EXISTING", "EX-CON-01", "tax_amount", "tax $500.00 > total $100.00",
           "Tax greater than total printed on the PDF", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    _, r = prun("e17.pdf", ["Invoice No: INV-5007", "Invoice Date: 2026-04-01", "Due Date: 2026-01-01", "Total Amount: $100.00"])
    record("E-17", G, "EXISTING", "EX-CON-02", "due_date", "due 2026-01-01 before invoice 2026-04-01",
           "Due date earlier than invoice date on the PDF", "INVALID", r[0]["status"], r[0]["status"] == "INVALID",
           "; ".join(r[0]["outcomes"]), scenario="Invalid", detect=True)

    _, r = prun("e18.pdf", [])
    job_status = None
    record("E-18", G, "EXISTING", "EX-REQ-01", "file", "PDF page with no text at all",
           "Blank PDF (no extractable text)", "MISSING", r[0]["status"] if r else "no records",
           bool(r) and r[0]["status"] == "MISSING", "; ".join(r[0]["outcomes"]) if r else "",
           scenario="Invalid", detect=True)

    _, r = prun("e19.pdf", ["Invoice No: INV-5008", "Invoice Date: 2026-04-01", "Total Amount: $100.00",
                            "Email: not-an-email"])
    record("E-19", G, "EXISTING", "EX-FMT-01", "email", "'Email: not-an-email' (no @)",
           "Text after an Email label that is not an address", "email field absent or INVALID, never VALID text",
           f"email={r[0]['data'].get('email')!r}; status={r[0]['status']}",
           r[0]["data"].get("email") in (None, "") or r[0]["status"] == "INVALID", scenario="Invalid")


# =========================================================================== Group F (upload API)
def run_group_f(pipe):
    pipe.reset()
    G = "U-Upload API"
    from fastapi.testclient import TestClient
    from app.main import app
    from app.models.user import User, UserRole
    from app.services.auth_service import create_access_token, hash_password
    mgr = User(name="M4 Manager", email="m4mgr@example.test", password_hash=hash_password("Mgr@12345"),
               role=UserRole.PROCESSING_MANAGER, is_active=True)
    pipe.db.add(mgr)
    pipe.db.commit()
    hdr = {"Authorization": "Bearer " + create_access_token({"sub": str(mgr.id), "role": mgr.role.value})}
    body = (HDR + "INV-F-1,2026-04-01,2026-04-30,a@b.com,100.00,10.00\n").encode()
    with TestClient(app) as client:
        r1 = client.post("/api/documents/upload", files={"file": ("f_original.csv", body, "text/csv")}, headers=hdr)
        record("U-01", G, "EXISTING", "EX-DOC-01", "file", "first upload of a CSV", "First upload of a new file",
               "201", r1.status_code, r1.status_code == 201, scenario="Valid")
        r2 = client.post("/api/documents/upload", files={"file": ("f_copy_renamed.csv", body, "text/csv")}, headers=hdr)
        record("U-02", G, "EXISTING", "EX-DOC-01", "file", "identical bytes, different file name",
               "Re-upload identical content under another name", "409", r2.status_code, r2.status_code == 409,
               str(r2.json().get("detail", ""))[:120], scenario="Invalid", detect=True)
        r3 = client.post("/api/documents/upload", files={"file": ("f_nearcopy.csv", body + b"\n", "text/csv")}, headers=hdr)
        record("U-03", G, "EXISTING", "EX-DOC-01", "file", "same data plus one trailing newline",
               "Near-identical content (1 extra byte): checksum is byte-exact, so accepted by design", "201",
               r3.status_code, r3.status_code == 201,
               "near-duplicates are only caught later by the record-level invoice-number check", scenario="Boundary")


# =========================================================================== Group G (review workflow)
def run_group_g(pipe):
    pipe.reset()
    G = "G-Review"
    from fastapi import HTTPException
    from app.services.review_service import ReviewService
    from app.models.extraction import ExtractedRecord
    svc = ReviewService(pipe.db)
    user = pipe.user

    # G-01 / G-02 / G-03 / G-04 / G-05 use one job with several records
    _, r = pipe.csv("g1.csv", HDR +
                    "INV-G-1,2026-04-01,2026-04-30,bad-email,100.00,10.00\n"      # row1: invalid email
                    "INV-G-2,2026-04-01,2026-04-30,ok@company.com,100.00,10.00\n"  # row2: valid
                    "INV-G-3,2026-04-01,2026-04-30,ok@company.com,100.00,150.00\n")  # row3: tax > total

    svc.update_field_value(r[0]["fids"]["email"], "good@company.com", user)
    pipe.db.expire_all()
    st = pipe.db.get(ExtractedRecord, r[0]["id"]).validation_status.value
    record("G-01", G, "EXISTING", "EX-REV-01", "email", "review edit: 'bad-email' -> 'good@company.com'",
           "Fixing an invalid field in the review screen", "record VALID", f"record {st}", st == "VALID", scenario="Valid")

    svc.update_field_value(r[1]["fids"]["email"], "bad", user)
    pipe.db.expire_all()
    st = pipe.db.get(ExtractedRecord, r[1]["id"]).validation_status.value
    record("G-02", G, "EXISTING", "EX-REV-01", "email", "review edit: valid -> 'bad'",
           "Breaking a valid field in the review screen", "record INVALID", f"record {st}", st == "INVALID",
           scenario="Invalid", detect=True)

    svc.update_field_value(r[0]["fids"]["invoice_date"], "2026-02-30", user)
    pipe.db.expire_all()
    st = pipe.db.get(ExtractedRecord, r[0]["id"]).validation_status.value
    record("G-03", G, "EXISTING", "EX-REV-01", "invoice_date", "review edit: invoice_date -> '2026-02-30'",
           "Reviewer types an impossible date", "record INVALID", f"record {st}", st == "INVALID",
           scenario="Invalid", detect=True)

    # G-04 stale field status: fix the TOTAL so the record is fine, is the TAX field state refreshed?
    svc.update_field_value(r[2]["fids"]["total_amount"], "1000.00", user)
    pipe.db.expire_all()
    rec = pipe.db.get(ExtractedRecord, r[2]["id"])
    from app.models.extraction import ExtractedField
    tax_state = pipe.db.get(ExtractedField, r[2]["fids"]["tax_amount"]).validation_status.value
    record("G-04", G, "EXISTING", "EX-REV-01", "tax_amount", "edit total 100 -> 1000 so tax 150 is now fine",
           "After an edit, are the OTHER fields' stored states refreshed?", "tax_amount field VALID",
           f"tax_amount field {tax_state} (record {rec.validation_status.value})", tax_state == "VALID",
           "only the edited field's state is updated", scenario="Valid")

    # G-05 approve INVALID record without override
    try:
        svc.approve_record(r[1]["id"], user, force_override=False)
        outcome = "approved (no block)"
    except HTTPException as e:
        outcome = f"blocked HTTP {e.status_code}"
    record("G-05", G, "EXISTING", "EX-APPR-01", "record", "approve INVALID record, no override",
           "Single-record approval of an INVALID record", "blocked HTTP 400", outcome, outcome == "blocked HTTP 400",
           scenario="Invalid", detect=True)

    # G-06 bulk approve with an INVALID record in the job
    _, r2 = pipe.csv("g2.csv", HDR +
                     "INV-G-4,2026-04-01,2026-04-30,ok@company.com,100.00,10.00\n"
                     "INV-G-5,2026-04-01,2026-04-30,ok@company.com,-100.00,10.00\n")
    bad_id = r2[1]["id"]
    job_id = pipe.db.get(ExtractedRecord, r2[0]["id"]).processing_job_id
    svc.approve_job_records(job_id, user)
    pipe.db.expire_all()
    bad = pipe.db.get(ExtractedRecord, bad_id)
    record("G-06", G, "EXISTING", "EX-APPR-01", "record", "'Approve All Records' on a job containing an INVALID record",
           "Bulk approval must not approve INVALID records (docstring: 'Approve all valid records')",
           "INVALID record NOT approved", f"{bad.validation_status.value} record is_approved={bad.is_approved}",
           not bad.is_approved, "bulk route skips the status check used by the single-record route",
           scenario="Invalid", detect=True)

    # G-07 duplicate via edit
    _, r3 = pipe.csv("g3.csv", HDR + "INV-G-6,2026-04-01,2026-04-30,ok@company.com,100.00,10.00\n")
    svc.update_field_value(r3[0]["fids"]["invoice_number"], "INV-G-4", user)  # exists from g2.csv
    pipe.db.expire_all()
    st = pipe.db.get(ExtractedRecord, r3[0]["id"]).validation_status.value
    record("G-07", G, "EXISTING", "EX-DUP-01", "invoice_number", "review edit: invoice_number -> existing 'INV-G-4'",
           "Reviewer changes an invoice number to one that already exists", "record WARNING", f"record {st}",
           st == "WARNING", scenario="Invalid", detect=True)

    # G-08 missing mandatory field cannot be supplied (no field row exists)
    _, r4 = pipe.csv("g4.csv", "foo,bar\n1,2\n")
    n_fields = len(r4[0]["fids"])
    record("G-08", G, "PROPOSED", "PR-REV-01", "record", "record with MISSING mandatory fields",
           "Can a reviewer enter a missing mandatory value? (edit needs an existing field row)",
           "editable rows for the missing fields", f"{n_fields} field rows exist for a MISSING record",
           n_fields > 0, "approval is possible only with force_override", scenario="Invalid")


# =========================================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write results to this JSON file")
    args = ap.parse_args()

    run_group_a()
    run_group_b()
    pipe = Pipe()
    run_group_c(pipe)
    run_group_d(pipe)
    run_group_e(pipe)
    run_group_f(pipe)
    run_group_g(pipe)

    print(f"pandas {pd.__version__} | python {sys.version.split()[0]}\n")
    print("| ID | Group | Kind | Rule | Description | Expected | Actual | Result | Notes |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in RESULTS:
        esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
        print(f"| {r['id']} | {r['group']} | {r['kind']} | {r['rule']} | {esc(r['description'])} | {esc(r['expected'])} | {esc(r['actual'])} | **{r['result']}** | {esc(r['note'])} |")
    c = lambda k: sum(r["result"] == k for r in RESULTS)
    print(f"\nTotal={len(RESULTS)}  PASS={c('PASS')}  PARTIAL={c('PARTIAL')}  FAIL(existing/PRD gap)={c('FAIL')}  GAP(proposed rule not implemented)={c('GAP')}")
    if args.json:
        Path(args.json).write_text(json.dumps(RESULTS, indent=2, default=str), encoding="utf-8")
        print(f"JSON written to {args.json}")


if __name__ == "__main__":
    main()
