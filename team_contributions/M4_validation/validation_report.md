# Validation Detection Rate Report

Formula (PRD section 8.4): **Validation Detection Rate = Correctly detected invalid values ÷ Total known invalid values × 100.**
Source: `scripts/m4_validation_probe.py` against commit `d4ef25d`; details in `validation_results.md` and `validation_test_cases.xlsx`. All data is synthetic.

## 1. Executive Summary
- Total synthetic test cases run: **126** (of these, 66 are known-invalid values that an existing or PRD-required rule should flag)
- Known invalid values: **66**
- Invalid values flagged by the validation system: **41** (36 under the correct category, 5 flagged under the wrong category)
- False positives (valid input wrongly flagged): **3** (A-48, C-07, C-09)
- **Validation Detection Rate: 62.1 %** (counting wrong-category flags as detected) · strict rate **54.5 %**

**Read with care:** the test set was built to probe tricky inputs and find gaps, so this rate describes *this test set*, not the share of all real-world errors DocuFlow catches. The PRD does not set a target rate, so none is assumed here.

## 2. Validation Rule Breakdown
| Rule Category | Injected Errors | Detected Errors | Detection Rate (%) | Notes |
|---|---|---|---|---|
| Required Fields | 12 | 10 | 83 | Missed: C-05, D-02 |
| Date Formats | 10 | 4 | 40 | Missed: A-22, A-23, A-26, A-28, D-08, E-15 |
| Email / Phone / Invoice-number Formats | 13 | 4 | 31 | Missed: A-13, A-14, A-15, A-16, A-40, A-41, A-42, A-43, A-55 |
| Amount & Currency Range | 16 | 14 | 88 | Missed: A-37, A-44 |
| Duplicate Invoices / Documents | 8 | 4 | 50 | Missed: C-03, C-04, D-06, D-07 |
| Review & approval workflow (extra) | 4 | 2 | 50 | Missed: G-03, G-06 |
| Record status precedence (extra) | 3 | 3 | 100 | All detected |

"Detected" counts PASS and PARTIAL results. Missed cases per category are listed so each can be traced to a finding (F-xx) in `validation_results.md`.