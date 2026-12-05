# Bug Report – M2 QA

## BUG-001: Invoice-specific validation applied to tested offer-letter PDF
- **Area:** Processing / validation / review
- **Proposed severity:** Medium; confirm with project lead
- **Status:** Observed on tested offer-letter sample

### Reproduction
1. Log in as an authorized uploader.
2. Upload a non-invoice PDF (tested sample: offer letter).
3. Start processing and open the extracted record.
4. Observe record validation status.
5. Correct visible company/date fields and save.
6. Attempt individual approval without override.

**Expected:** Non-invoice documents should not be marked missing solely because invoice-only fields are absent; rules should match document category/workflow.

**Actual:** The tested offer-letter record remained `MISSING`; approval was blocked.

**Evidence:** `app/validators/engine.py` requires `invoice_number`, `total_amount`, and invoice date or `date`. `app/services/processing_service.py` calls `validate_record(record_data)` without passing a document category. The upload endpoint stores file format and has no separate category parameter. Manual field correction updated visible values, but record-level status remained `MISSING`.

**Suggested investigation:** Confirm supported document categories and apply category-specific rules. Recalculate record status using the applicable rules after correction.

---

## BUG-002: Inaccurate extraction from tested offer-letter PDF
- **Area:** Extraction
- **Proposed severity:** Medium; confirm with project lead
- **Status:** Observed on one sample; broader regression testing required

### Reproduction
1. Upload and process the tested offer-letter PDF.
2. Open the extracted record.
3. Compare company/date values with the source.

**Expected:** Values match the source or are flagged for review with suitable confidence.

**Actual:** Some company/date-related values were inaccurate and required manual correction.

**Evidence:** Manual comparison of source and review UI; inspected pattern extractor has invoice/business patterns but no dedicated offer-letter patterns for joining date, role, employee ID, or stipend. Attach redacted screenshots if available.

**Suggested investigation:** Confirm offer letters are supported. If yes, add category-aware extraction patterns and regression samples; otherwise clarify supported types.

---

## Code-review observation – not confirmed at runtime
Bulk approval code appeared not to apply the same validation-status guard as individual approval. This path was not executed. Treat as a review observation, not a confirmed defect, until safely verified in an isolated test.
