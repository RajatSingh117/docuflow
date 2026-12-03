# Test Summary – DocuFlow M2

| Activity | Result |
|---|---|
| Dependency installation/database initialization | Completed |
| Application startup | Successful |
| `pytest tests/ -v` | 86 passed, 0 failed |
| `pytest -v` | Blocked during collection by M3 OCR evaluation import error |
| Admin login/dashboard | PASS – manual observation |
| Manager login/dashboard | PASS – manual observation |
| Viewer login/dashboard | PASS – manual observation |
| PDF upload | PASS – manual observation |
| PDF processing | PASS – job reached `NEEDS_REVIEW` |
| Manual field correction | PASS – corrected values displayed |
| Offer-letter extraction accuracy | FAIL – some company/date values inaccurate |
| Approval after correction | BLOCKED – record remained `MISSING` |

## Full-suite blocker
`pytest -v` stopped during collection in `team_contributions/M3_ocr_evaluation/tests/test_m3_evaluation.py`. It imports `extract` from `app.processors`, but that name is not exported. Tests did not begin under this command.

## Counts from recorded session
- Focused automated tests passed: 86; failed: 0.
- Full-suite collection blockers: 1.
- Manual successful scenarios recorded: 6 (three role dashboards, PDF upload, PDF processing, field correction).
- Manual issues/blocked outcomes: extraction inaccuracy and approval blocked by record status.
- Additional manual scenarios: NOT RUN; see `edge_case_testing.md` and `test_cases.xlsx`.

The 86 passes are automated repository tests, not 86 manual scenarios. Update counts after further execution.
