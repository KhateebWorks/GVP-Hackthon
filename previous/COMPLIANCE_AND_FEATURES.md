# SevaSetu AI — PS-INFRA-03 Compliance Checklist & Feature Matrix

> All seeded applications, documents, and service criteria are **synthetic demonstration data**.
> **Core Principle:** *AI assists. Applicants confirm. Authorities decide.*

## 1. Official Problem Statement Requirement Mapping

| # | PS-INFRA-03 Requirement | Module(s) | Automated Test Case | Status |
|---|---|---|---|---|
| 1 | Review public-service applications before submission | `sevasetu/validation/engine.py`, `templates/applicant/apply.html` | `test_01_missing_fields_and_invalid_formats` | Tested |
| 2 | Identify missing mandatory fields | `sevasetu/validation/engine.py` | `test_01_missing_fields_and_invalid_formats` | Tested |
| 3 | Detect inconsistent information across application fields | `sevasetu/validation/engine.py`, `sevasetu/validation/fuzzy.py` | `test_10_synthetic_benchmark_precision_recall_f1` | Tested |
| 4 | Detect inconsistencies between application info and uploaded documents | `sevasetu/ocr/extractor.py`, `sevasetu/validation/engine.py` | `test_02_cross_document_ocr_inconsistency_and_expiry` | Tested |
| 5 | Identify invalid document formats (plus corrupted & unreadable) | `sevasetu/security.py`, `sevasetu/ocr/extractor.py` | `test_03_corrupted_and_unsupported_documents` | Tested |
| 6 | Detect likely data-entry errors (typos, digits in names, bad dates, outliers) | `sevasetu/validation/fuzzy.py`, `sevasetu/validation/engine.py` | `test_10_synthetic_benchmark_precision_recall_f1` | Tested |
| 7 | Provide clear explanations of detected issues (severity, rule, certainty) | `sevasetu/validation/engine.py`, `static/js/apply.js` | `test_01_missing_fields_and_invalid_formats` | Tested |
| 8 | Support multilingual explanations (English, Hindi, Telugu) | `sevasetu/i18n.py`, `sevasetu/validation/rules_catalog.py` | `test_08_rbac_isolation_and_language_switch` | Tested |
| 9 | Suggest appropriate corrections (applicant-controlled, explicit confirm) | `sevasetu/routes/applicant_api.py`, `static/js/apply.js` | `test_04_applicant_confirmed_correction_and_audit_trail` | Tested |
| 10 | Never automatically alter official records | `sevasetu/routes/applicant_api.py`, `sevasetu/routes/officer_api.py` | `test_04_applicant_confirmed_correction_and_audit_trail` | Tested |
| 11 | Support configurable validation rules for different government services | `sevasetu/models.py`, `sevasetu/routes/admin_api.py` | `test_09_admin_rule_simulator_and_officer_decision` | Tested |
| 12 | Maintain a complete audit trail (with sensitive-data redaction) | `sevasetu/audit.py`, `sevasetu/security.py` | `test_04_applicant_confirmed_correction_and_audit_trail` | Tested |
| 13 | Reduce avoidable application rejections (pre-submission readiness report) | `sevasetu/reports/exporter.py`, `templates/applicant/apply.html` | `test_09_admin_rule_simulator_and_officer_decision` | Tested |
| 14 | Ensure final decisions remain with the responsible government authority | `sevasetu/routes/officer_api.py`, `templates/officer/dashboard.html` | `test_09_admin_rule_simulator_and_officer_decision` | Tested |

## 2. Detailed Feature Status Checklist

| Feature | Status | Notes |
|---|---|---|
| Three-role RBAC (Applicant, Officer, Admin) | Tested | Scrypt hashing, CSRF, HTTP-only session cookies |
| 4 configurable services (Scholarship, Income, Caste, Welfare) | Implemented | Clearly labelled sample demo criteria |
| Hybrid validation engine (rules + fuzzy + cross-field + cross-doc + anomalies) | Tested | Distinguishes confirmed errors, potential inconsistencies, uncertain AI |
| PDF text-layer OCR (`pypdf`) & image readability diagnostics (`Pillow`) | Tested | Real extraction; side-by-side preview & confirm |
| Scanned-image OCR (`Tesseract`) | Requires external credentials | Optional host binary (`TESSERACT_CMD`); gracefully falls back to readability + honest status when binary is not installed |
| Applicant-controlled correction assistant | Tested | Preserves original + confirmed value, requires explicit confirmation |
| Multilingual UI & rule explanations (EN / HI / TE) | Tested | Language switch preserves saved application data |
| Banking basic validation (IFSC regex + lookup + confirm match + masking) | Tested | Fernet-encrypted account storage; refuses PIN/OTP/CVV |
| External bank account ownership verification | Simulated for demonstration | Real sandbox adapter implemented in `provider.py`; requires `BANK_VERIFY_API_URL` & `BANK_VERIFY_API_KEY` |
| Razorpay Test Mode payment gateway | Simulated for demonstration | Real HMAC-SHA256 verification & webhook implemented; requires `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` |
| MySQL 8+ production database support | Implemented | Complete `schema_mysql.sql` + `PyMySQL` via `DATABASE_URL`; zero-config SQLite default for local demos |
| Duplicate application detection | Tested | Exact & fuzzy matching; warns only, never auto-rejects |
| Document expiry detection | Tested | Flags expired dates parsed from uploaded documents |
| Admin Rule Simulator (dry-run before activation) | Tested | Evaluates candidate rule against sample payload without saving |
| PDF & CSV reports (live DB metrics only) | Tested | Built with ReportLab & Python `csv` |
| 11-step Scholarship Demonstration workflow | Implemented | Accessible at `/demo` with synthetic pre-seeded `SS-2026-DEMO01` |
| Precision / Recall / F1 evaluation | Tested | Evaluated on labelled **synthetic** dataset (`n=12`) — NOT real-world accuracy |
| Real-world accuracy benchmark | Known limitation | Requires real, anonymized historical government application datasets |
