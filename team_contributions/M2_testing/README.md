# M2 – Testing & Quality Assurance

## Contribution
This folder contains the M2 test plan, test cases, defect report, execution summary, and edge-case record for DocuFlow.

## Environment
Windows; Python 3.13.14; virtual environment; dependencies from `requirements.txt`; SQLite; FastAPI/Uvicorn; branch `feature/m2-testing`.

## Work completed
- Installed dependencies, initialized the local database, and started the application.
- `pytest tests/ -v`: 86 passed, 0 failed.
- `pytest -v`: collection blocked by an import error in `team_contributions/M3_ocr_evaluation/tests/test_m3_evaluation.py`; it imports `extract` from `app.processors`, where that name is not exported.
- Manually checked Admin, Processing Manager, and Viewer login/dashboard navigation.
- Uploaded a PDF and observed successful processing to `NEEDS_REVIEW`.
- Corrected visible company/date fields in a tested offer-letter record.
- The offer-letter record remained `MISSING`; individual approval was blocked.
- Some company/date values were inaccurate in the tested offer-letter extraction.
- Inspected related source code; no files under `app/` were modified.

## Findings
1. Invoice-specific mandatory validation affected the tested non-invoice offer letter.
2. Some offer-letter company/date values were extracted inaccurately.
3. Bulk approval code review raised a possible validation-guard inconsistency; not confirmed at runtime.

These findings apply to the tested sample and inspected paths, not necessarily every non-invoice document.

## Run focused tests
```powershell
pytest tests/ -v
```

Use synthetic/public samples for further tests. Do not commit `.env`, databases, credentials, original personal documents, or screenshots exposing personal data. Unexecuted tests are marked NOT RUN in the test records.
