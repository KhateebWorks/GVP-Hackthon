"""Database seeder for SevaSetu AI (synthetic demo records only)."""
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import current_app

from sevasetu import db
from sevasetu.audit import log_audit, notify_user
from sevasetu.models import (
    Application,
    ApplicationDocument,
    BankingRecord,
    BankIfscReference,
    Department,
    Service,
    User,
    ValidationRule,
)
from sevasetu.ocr.extractor import compute_sha256, process_document
from sevasetu.ocr.generator import (
    generate_demo_bank_passbook_pdf,
    generate_demo_identity_pdf,
    generate_demo_income_pdf,
)
from sevasetu.security import encrypt_value, hash_password, mask_account_number
from sevasetu.validation.engine import run_validation
from sevasetu.validation.rules_catalog import (
    DEFAULT_RULES,
    DEPARTMENTS,
    IFSC_REFERENCE,
    SERVICES_CATALOG,
)


def seed_if_empty():
    if Service.query.first() is not None:
        return
    seed_core()
    seed_demo_data()


def seed_core():
    # Departments
    dept_map = {}
    for d in DEPARTMENTS:
        existing = Department.query.filter_by(code=d["code"]).first()
        if not existing:
            existing = Department(code=d["code"], name=d["name"], description=d["description"])
            db.session.add(existing)
            db.session.flush()
        dept_map[d["code"]] = existing

    # IFSC reference table
    for ref in IFSC_REFERENCE:
        if not BankIfscReference.query.filter_by(ifsc_code=ref["ifsc_code"]).first():
            db.session.add(BankIfscReference(**ref))

    # Services
    svc_map = {}
    for s in SERVICES_CATALOG:
        existing = Service.query.filter_by(code=s["code"]).first()
        if not existing:
            existing = Service(
                code=s["code"],
                name_en=s["name_en"],
                name_hi=s["name_hi"],
                name_te=s["name_te"],
                description_en=s["description_en"],
                description_hi=s["description_hi"],
                description_te=s["description_te"],
                department_id=dept_map[s["department_code"]].id,
                requires_banking=s["requires_banking"],
                has_application_fee=s["has_application_fee"],
                fee_amount_inr=s["fee_amount_inr"],
                is_demo_config=s["is_demo_config"],
                fields_schema_json=json.dumps(s["fields_schema"], ensure_ascii=False),
                required_docs_json=json.dumps(s["required_docs"], ensure_ascii=False),
            )
            db.session.add(existing)
            db.session.flush()
        svc_map[s["code"]] = existing

    # Default validation rules
    for r in DEFAULT_RULES:
        if not ValidationRule.query.filter_by(rule_code=r["rule_code"]).first():
            sid = svc_map[r["service_code"]].id if r["service_code"] else None
            db.session.add(ValidationRule(
                service_id=sid,
                rule_code=r["rule_code"],
                category=r["category"],
                field_name=r["field_name"],
                rule_type=r["rule_type"],
                params_json=json.dumps(r["params"]),
                severity=r["severity"],
                message_en=r["message_en"],
                message_hi=r["message_hi"],
                message_te=r["message_te"],
                suggestion_en=r["suggestion_en"],
                suggestion_hi=r["suggestion_hi"],
                suggestion_te=r["suggestion_te"],
                is_active=True,
                is_demo_rule=True,
            ))

    db.session.commit()


def seed_demo_data():
    """Create clearly labelled demo accounts and a sample Scholarship application."""
    dept_edu = Department.query.filter_by(code="EDU").first()
    dept_rev = Department.query.filter_by(code="REV").first()

    def ensure_user(email, full_name, role, password, phone, dept_id=None, lang="en"):
        u = User.query.filter_by(email=email).first()
        if not u:
            u = User(
                full_name=full_name,
                email=email,
                phone=phone,
                password_hash=hash_password(password),
                role=role,
                preferred_language=lang,
                department_id=dept_id,
            )
            db.session.add(u)
            db.session.flush()
        return u

    citizen = ensure_user("rajesh.demo@sevasetu.in", "Rajesh Kumar", "applicant", "Citizen@123", "9876543210")
    citizen2 = ensure_user("ananya.demo@sevasetu.in", "Ananya Reddy", "applicant", "Citizen@123", "9123456789")
    officer = ensure_user("officer.edu@sevasetu.in", "Dr. Meera Nair", "officer", "Officer@123", "9000112233", dept_edu.id if dept_edu else None)
    officer_rev = ensure_user("officer.rev@sevasetu.in", "Arjun Deshmukh", "officer", "Officer@123", "9000445566", dept_rev.id if dept_rev else None)
    admin = ensure_user("admin@sevasetu.in", "Vikram Rao (Admin)", "admin", "Admin@123", "9000998877")

    schol = Service.query.filter_by(code="scholarship").first()
    income_svc = Service.query.filter_by(code="income_certificate").first()

    # Create a ready-to-inspect synthetic scholarship application with deliberate errors for the demo!
    if not Application.query.filter_by(reference_no="SS-2026-DEMO01").first():
        app_demo = Application(
            reference_no="SS-2026-DEMO01",
            applicant_id=citizen.id,
            service_id=schol.id,
            assigned_officer_id=officer.id,
            status="draft",
            is_synthetic_demo=True,
            language_used="en",
            form_data_json=json.dumps({
                "full_name": "Rajesh Kumar",
                "father_name": "Suresh Kumar",
                "date_of_birth": "15/06/2004",  # Deliberate wrong format
                "email": "rajesh.demo@sevasetu.in",
                "phone": "9876543210",
                "address": "Plot 14, Secunderabad, Hyderabad",
                "pin_code": "500003",
                "institution_name": "",  # Deliberate missing mandatory field
                "course_name": "B.Tech Computer Science",
                "annual_income": "180000",
                "category": "OBC",
                "id_document_number": "DEMO-ID-4521-9087",
            }),
            retention_expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=180),
        )
        db.session.add(app_demo)
        db.session.flush()

        # Deliberate incomplete banking detail (missing branch & unconfirmed account)
        brec = BankingRecord(
            application_id=app_demo.id,
            account_holder_name="Rajesh Kumar",
            bank_name="State Bank of India",
            branch_name="",
            account_number_encrypted=encrypt_value("30948271654"),
            account_number_masked=mask_account_number("30948271654"),
            account_number_last4="1654",
            confirm_matched=False,
            ifsc_code="SBIN0001234",
            account_type="Savings",
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            is_simulated_mode=True,
            verification_status="Verification Pending",
        )
        db.session.add(brec)

        # Attach 3 crisp synthetic PDF documents
        upload_dir = Path(current_app.config["UPLOAD_DIR"])
        upload_dir.mkdir(parents=True, exist_ok=True)
        for doc_type, fname, pdf_bytes in [
            ("identity_proof", "synthetic_identity_rajesh.pdf", generate_demo_identity_pdf("Rajesh K.", "2004-06-15")),
            ("income_certificate", "synthetic_income_rajesh.pdf", generate_demo_income_pdf("Rajesh Kumar", "180000", "2025-03-31")),
            ("bank_passbook", "synthetic_passbook_rajesh.pdf", generate_demo_bank_passbook_pdf("Rajesh Kumar")),
        ]:
            stored = f"{uuid.uuid4().hex}_{fname}"
            fpath = upload_dir / stored
            fpath.write_bytes(pdf_bytes)
            ocr = process_document(fpath, doc_type)
            db.session.add(ApplicationDocument(
                application_id=app_demo.id,
                doc_type=doc_type,
                original_filename=fname,
                stored_filename=stored,
                mime_type="application/pdf",
                file_size_bytes=len(pdf_bytes),
                sha256_hash=compute_sha256(fpath),
                is_valid_format=True,
                is_readable=ocr["is_readable"],
                readability_score=ocr["readability_score"],
                ocr_engine=ocr["ocr_engine"],
                ocr_status=ocr["ocr_status"],
                detected_doc_class=ocr["detected_doc_class"],
                extracted_text=ocr["extracted_text"],
                extracted_fields_json=json.dumps(ocr["extracted_fields"]),
                expiry_date=ocr["expiry_date"],
                is_expired=ocr["is_expired"],
            ))

        db.session.flush()
        run_validation(app_demo, triggered_by=citizen, commit=False)
        log_audit("application_created", user=citizen, application=app_demo, details={"synthetic_demo": True})
        notify_user(
            citizen.id,
            "Sample Scholarship Application Ready",
            "SS-2026-DEMO01 has been seeded with intentional sample errors so you can explore OCR comparison, correction assistant, banking checks, and officer review.",
            title_hi="नमूना छात्रवृत्ति आवेदन तैयार है",
            message_hi="SS-2026-DEMO01 में जानबूझकर नमूना त्रुटियाँ जोड़ी गई हैं ताकि आप AI सत्यापन का अनुभव कर सकें।",
            title_te="నమూనా స్కాలర్‌షిప్ దరఖాస్తు సిద్ధంగా ఉంది",
            message_te="SS-2026-DEMO01 లో AI ధృవీకరణను పరిశీలించడానికి నమూనా లోపాలు ఉన్నాయి.",
            application_id=app_demo.id,
            level="info",
        )

    # Second submitted application so Officer & Admin dashboards show live real data
    if not Application.query.filter_by(reference_no="SS-2026-DEMO02").first() and income_svc:
        app2 = Application(
            reference_no="SS-2026-DEMO02",
            applicant_id=citizen2.id,
            service_id=income_svc.id,
            assigned_officer_id=officer_rev.id,
            status="under_review",
            is_synthetic_demo=True,
            validation_acknowledged=True,
            acknowledged_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1),
            submitted_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1),
            form_data_json=json.dumps({
                "full_name": "Ananya Reddy",
                "father_name": "Ramesh Reddy",
                "date_of_birth": "1999-11-22",
                "email": "ananya.demo@sevasetu.in",
                "phone": "9123456789",
                "address": "House 8-2-11, Banjara Hills, Hyderabad",
                "pin_code": "500034",
                "occupation": "Junior Lab Assistant",
                "annual_income": "240000",
                "purpose": "Education Loan Support",
            }),
            retention_expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=180),
        )
        db.session.add(app2)
        db.session.flush()
        run_validation(app2, triggered_by=citizen2, commit=False)
        app2.status = "under_review"
        log_audit("application_submitted", user=citizen2, application=app2, details={"synthetic_demo": True})

    db.session.commit()
