# SevaSetu AI

**Smarter Validation. Better Applications. Zero Avoidable Errors.**

SevaSetu AI is an intelligent, full-stack pre-submission validation platform for public-service applications (entrance examinations, government certificates, scholarships, recruitment, banking/DBT checks, and welfare schemes).

> **Disclaimer:** SevaSetu AI is a pre-submission validation assistant. It does not replace government portals, approve applications, verify live bank accounts without an authorized banking API, or modify official records.

## Key Features
- **Configurable Service Engine**: 6 categories, dynamic forms, validation rules, document checklists, and rule version management.
- **AI Document Intelligence**: PDF text extraction (`pypdf`), image quality assessment (resolution, blur, blankness, exposure via `Pillow`), and optional Tesseract OCR (`pytesseract`).
- **Semantic Field Mapping**: Configurable canonical alias system (`Candidate Name` ↔ `Full Name` → `applicant_name`) with ambiguity detection (`Parent/Guardian Name` → *Needs Review*) and alias versioning.
- **Manual vs Document & Multi-Document Cross-Verification**: Detects mismatches and spelling variations using date, phone, numeric, and fuzzy (`rapidfuzz`) normalization.
- **User-Controlled Correction Assistant**: Every mismatch offers *Accept Suggested Value*, *Keep Existing Value*, or *Manual Review* — logged in Correction History and Audit Trail.
- **Banking & DBT Checks**: Account number (9–18 digits) & IFSC format checks, passbook holder comparison, and automatic account masking. Never requests PIN, OTP, CVV, or passwords.
- **Transparent Readiness Score (0–100)**: Itemized deductions; zero penalty for unavailable external checks.
- **Smart Validation Reports**: Downloadable PDF reports (ReportLab) and side-by-side report comparison diff.
- **Multilingual UI & Offline AI Assistant**: English, Telugu (తెలుగు), and Hindi (हिन्दी) with deterministic rule-based explanations (no paid AI API required).
- **Admin Console & Audit Trail**: Manage services, fields, rules, versions, semantic aliases, translations, and immutable audit logs.

## Demo Accounts
- **Citizen:** `demo@sevasetu.ai` / `Demo@123`
- **Admin:** `admin@sevasetu.ai` / `Admin@123`

## Quick Start (Windows PowerShell)
```powershell
cd new-app
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python scripts/generate_samples.py
python app.py
```
Open `http://127.0.0.1:5000`.

## Running Tests
```powershell
.\.venv\Scripts\pytest.exe -v
```

## MySQL Setup
To switch from the default zero-setup SQLite database to MySQL 8.0+:
1. Run `schema_mysql.sql` in MySQL.
2. Set `DATABASE_URL=mysql+pymysql://user:password@localhost:3306/sevasetu_ai` in `.env`.

## Optional Tesseract OCR
For OCR on scanned JPG/PNG images, install Tesseract OCR and set `TESSERACT_CMD` in `.env` if it is not on your `PATH`. Text-searchable PDFs work out of the box via `pypdf`.
