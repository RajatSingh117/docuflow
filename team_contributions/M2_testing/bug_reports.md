# Bug Reports Tracking – M2 QA

## BUG-001: Invoice-specific validation applied to non-invoice documents

| Field | Details |
|---|---|
| Bug ID | BUG-001 |
| Title | Invoice-specific validation applied to offer letter |
| Module | Document Processing / Validation |
| Severity | Medium |
| Status | Identified – requires developer review |

**Reproduction Steps:**
1. Log in as an authorized user.
2. Upload a non-invoice PDF (offer letter).
3. Start document processing.
4. Open the extracted record for review.
5. Observe the record validation status.
6. Correct the visible company/date fields and save.
7. Attempt to approve the record.

**Expected Result:** Non-invoice documents should not be marked missing solely because invoice-specific fields are absent.

**Actual Result:** The offer-letter record remained MISSING because mandatory invoice fields were absent. Approval was blocked.

**Evidence:** `app/validators/engine.py`, `app/services/processing_service.py`, and manual UI observations.

**Suggested Fix:** Apply validation rules according to document category.

---

## BUG-002: Inaccurate extraction from offer-letter PDF

| Field | Details |
|---|---|
| Bug ID | BUG-002 |
| Title | Incorrect company/date extraction from offer letter |
| Module | Document Extraction |
| Severity | Medium |
| Status | Observed – requires further testing |

**Reproduction Steps:**
1. Upload the tested offer-letter PDF.
2. Start processing.
3. Open the extracted record.
4. Compare extracted values with the original PDF.

**Expected Result:** Extracted values should accurately match the source document.

**Actual Result:** Some company/date-related values were extracted incorrectly. Manual correction was required.

**Evidence:** Manual comparison of the source PDF and review page; inspected pattern extractor code.

**Suggested Fix:** Investigate document-specific extraction patterns for offer letters.

---

## Additional Code Review Observation

The bulk approval service appears not to apply the same validation-status check as individual record approval. This has not been verified through runtime testing and is not yet classified as a confirmed defect.