"""Applicant REST APIs: services, drafts, uploads + OCR, validation, correction assistant,
banking validation + external verification, optional Razorpay payments, submission, notifications, reports.
"""
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file, session

from sevasetu import db
from sevasetu.audit import log_audit, notify_user
from sevasetu.banking.provider import is_sandbox_configured, verify_bank_account_external
from sevasetu.banking.validator import lookup_ifsc, validate_banking_details
from sevasetu.models import (
    Application,
    ApplicationDocument,
    AuditLog,
    BankingRecord,
    BankVerificationLog,
    ConsentRecord,
    CorrectionHistory,
    Notification,
    PaymentTransaction,
    Service,
    User,
    ValidationIssue,
    ValidationRun,
)
from sevasetu.ocr.extractor import compute_sha256, process_document
from sevasetu.ocr.generator import (
    generate_demo_bank_passbook_pdf,
    generate_demo_identity_pdf,
    generate_demo_income_pdf,
)
from sevasetu.payments.razorpay_service import (
    create_payment_order,
    is_razorpay_configured,
    verify_checkout_signature,
)
from sevasetu.reports.exporter import generate_application_validation_pdf
from sevasetu.security import (
    decrypt_value,
    encrypt_value,
    get_current_user,
    login_required,
    mask_account_number,
    role_required,
    safe_strip,
    sanitize_filename,
    validate_magic_bytes,
)
from sevasetu.validation.engine import run_validation

applicant_api_bp = Blueprint("applicant_api", __name__)


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _check_app_access(app_obj: Application, user: User, write: bool = False):
    if user.role == "admin":
        return True
    if user.role == "applicant":
        return app_obj.applicant_id == user.id
    if user.role == "officer":
        return (not write) and app_obj.assigned_officer_id == user.id
    return False


def _pick_officer(service: Service):
    if service.department_id:
        o = User.query.filter_by(role="officer", department_id=service.department_id, is_active=True).first()
        if o:
            return o
    return User.query.filter_by(role="officer", is_active=True).first()


# ---------------------------------------------------------------------------
# Services & Dashboard Summary
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/services", methods=["GET"])
def api_list_services():
    lang = session.get("lang", "en")
    svcs = Service.query.filter_by(is_active=True).order_by(Service.id.asc()).all()
    return jsonify({"services": [s.to_dict(lang) for s in svcs]})


@applicant_api_bp.route("/api/ifsc/<string:code>", methods=["GET"])
def api_ifsc_lookup(code):
    ref = lookup_ifsc(code)
    if not ref:
        return jsonify({"found": False, "message": "IFSC format checked; code not in local demo directory."}), 200
    return jsonify({"found": True, "reference": ref.to_dict()})


@applicant_api_bp.route("/api/applicant/dashboard", methods=["GET"])
@role_required("applicant")
def api_applicant_dashboard():
    user = get_current_user()
    lang = session.get("lang", "en")
    apps = Application.query.filter_by(applicant_id=user.id).order_by(Application.updated_at.desc()).all()
    notifs = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).limit(10).all()
    audits = AuditLog.query.filter_by(user_id=user.id).order_by(AuditLog.timestamp.desc()).limit(12).all()

    counts = {
        "total": len(apps),
        "draft": sum(1 for a in apps if a.status == "draft"),
        "needs_correction": sum(1 for a in apps if a.status in ("needs_correction", "info_requested")),
        "ready": sum(1 for a in apps if a.status == "validated_ready"),
        "submitted": sum(1 for a in apps if a.status in ("submitted", "under_review", "approved", "rejected")),
        "avg_readiness": round(sum(a.readiness_score or 0 for a in apps) / len(apps), 1) if apps else 0.0,
    }
    return jsonify({
        "user": user.to_dict(),
        "counts": counts,
        "applications": [a.to_summary(lang) for a in apps],
        "notifications": [n.to_dict(lang) for n in notifs],
        "recent_activity": [x.to_dict() for x in audits],
    })


@applicant_api_bp.route("/api/notifications/<int:nid>/read", methods=["POST"])
@login_required
def api_mark_notification_read(nid):
    user = get_current_user()
    n = Notification.query.get_or_404(nid)
    if n.user_id != user.id and user.role != "admin":
        return jsonify({"error": "Access denied."}), 403
    n.is_read = True
    db.session.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Applications CRUD
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications", methods=["GET"])
@role_required("applicant", "admin")
def api_list_applications():
    user = get_current_user()
    lang = session.get("lang", "en")
    q = Application.query
    if user.role == "applicant":
        q = q.filter_by(applicant_id=user.id)
    apps = q.order_by(Application.updated_at.desc()).all()
    return jsonify({"applications": [a.to_summary(lang) for a in apps]})


@applicant_api_bp.route("/api/applications", methods=["POST"])
@role_required("applicant")
def api_create_application():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    service_id = data.get("service_id")
    svc = db.session.get(Service, service_id) if service_id else None
    if not svc or not svc.is_active:
        return jsonify({"error": "Invalid service selected."}), 400

    form_data = data.get("form_data") if isinstance(data.get("form_data"), dict) else {}
    # Ensure no sensitive payment/auth fields are accepted into form_data
    forbidden = {"password", "otp", "cvv", "pin", "atm_pin", "upi_pin", "card_number"}
    cleaned_form = {str(k): safe_strip(v, 500) for k, v in form_data.items() if str(k).lower() not in forbidden}

    officer = _pick_officer(svc)
    ref_no = f"SS-{datetime.now().year}-{uuid.uuid4().hex[:6].upper()}"
    app_obj = Application(
        reference_no=ref_no,
        applicant_id=user.id,
        service_id=svc.id,
        assigned_officer_id=officer.id if officer else None,
        status="draft",
        language_used=session.get("lang", "en"),
        form_data_json=json.dumps(cleaned_form, ensure_ascii=False),
        is_synthetic_demo=bool(data.get("is_synthetic_demo", False)),
        retention_expires_at=_utcnow() + timedelta(days=current_app.config["DOCUMENT_RETENTION_DAYS"]),
    )
    db.session.add(app_obj)
    db.session.flush()
    log_audit("application_created", user=user, application=app_obj, entity_type="application", entity_id=app_obj.id,
              details={"service_code": svc.code, "synthetic": app_obj.is_synthetic_demo})
    db.session.commit()
    return jsonify({"application": _serialize_full_application(app_obj)}), 201


@applicant_api_bp.route("/api/applications/<int:app_id>", methods=["GET"])
@login_required
def api_get_application(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=False):
        return jsonify({"error": "Access denied."}), 403
    return jsonify({"application": _serialize_full_application(app_obj)})


@applicant_api_bp.route("/api/applications/<int:app_id>", methods=["PUT"])
@role_required("applicant")
def api_update_application(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if app_obj.status in ("submitted", "under_review", "approved", "rejected"):
        return jsonify({"error": "Submitted applications cannot be modified directly."}), 409

    data = request.get_json(silent=True) or {}
    incoming = data.get("form_data")
    if not isinstance(incoming, dict):
        return jsonify({"error": "form_data object is required."}), 400

    old_form = app_obj.form_data()
    forbidden = {"password", "otp", "cvv", "pin", "atm_pin", "upi_pin", "card_number"}
    new_form = dict(old_form)
    for k, v in incoming.items():
        if str(k).lower() in forbidden:
            continue
        new_form[str(k)] = safe_strip(v, 500)

    app_obj.form_data_json = json.dumps(new_form, ensure_ascii=False)
    app_obj.language_used = session.get("lang", "en")
    log_audit(
        "application_updated",
        user=user,
        application=app_obj,
        entity_type="application",
        entity_id=app_obj.id,
        original_value=old_form,
        new_value=new_form,
    )
    # Keep readiness & validation issues in sync whenever an already-validated draft is edited
    if ValidationRun.query.filter_by(application_id=app_obj.id).first() is not None and old_form != new_form:
        run_validation(app_obj, triggered_by=user, commit=False)
    db.session.commit()
    return jsonify({"application": _serialize_full_application(app_obj)})


@applicant_api_bp.route("/api/applications/<int:app_id>", methods=["DELETE"])
@role_required("applicant", "admin")
def api_delete_application(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if user.role == "applicant" and app_obj.applicant_id != user.id:
        return jsonify({"error": "Access denied."}), 403
    if user.role == "applicant" and app_obj.status not in ("draft", "needs_correction", "validated_ready"):
        return jsonify({"error": "Only draft/unsubmitted applications can be deleted."}), 409

    # Remove stored uploaded files cleanly
    upload_dir = Path(current_app.config["UPLOAD_DIR"])
    for doc in app_obj.documents:
        fp = upload_dir / doc.stored_filename
        if fp.exists():
            try:
                fp.unlink()
            except Exception:
                pass
    log_audit("application_deleted", user=user, application=app_obj, entity_type="application", entity_id=app_obj.id)
    db.session.delete(app_obj)
    db.session.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Documents & OCR Intelligence
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications/<int:app_id>/documents", methods=["POST"])
@role_required("applicant")
def api_upload_document(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if app_obj.status in ("submitted", "under_review", "approved", "rejected"):
        return jsonify({"error": "Cannot upload documents after submission."}), 409

    file = request.files.get("file")
    doc_type = safe_strip(request.form.get("doc_type") or "identity_proof", 60)
    if not file or not file.filename:
        return jsonify({"error": "No file selected."}), 400

    orig_name = sanitize_filename(file.filename)
    ext = orig_name.rsplit(".", 1)[-1].lower() if "." in orig_name else ""
    if ext not in current_app.config["ALLOWED_EXTENSIONS"]:
        return jsonify({
            "error": f"Unsupported file format '.{ext}'. Allowed: PDF, JPG, JPEG, PNG.",
            "code": "unsupported_format",
        }), 400

    raw_bytes = file.read()
    if len(raw_bytes) == 0:
        return jsonify({"error": "Uploaded file is empty."}), 400
    if len(raw_bytes) > current_app.config["MAX_CONTENT_LENGTH"]:
        return jsonify({"error": f"File exceeds {current_app.config['MAX_UPLOAD_MB']} MB size limit."}), 413

    valid_magic = validate_magic_bytes(raw_bytes, ext)
    upload_dir = Path(current_app.config["UPLOAD_DIR"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{orig_name}"
    file_path = upload_dir / stored_name
    file_path.write_bytes(raw_bytes)

    sha = compute_sha256(file_path)
    is_dup = ApplicationDocument.query.filter_by(application_id=app_obj.id, sha256_hash=sha).first() is not None

    if valid_magic:
        ocr = process_document(file_path, doc_type)
    else:
        ocr = {
            "ok": False,
            "ocr_engine": "magic_byte_validator",
            "ocr_status": "corrupted",
            "extracted_text": "",
            "extracted_fields": {},
            "detected_doc_class": "unknown",
            "readability_score": 0.0,
            "is_readable": False,
            "expiry_date": None,
            "is_expired": False,
            "notes": ["File content header does not match its declared extension."],
        }

    doc_rec = ApplicationDocument(
        application_id=app_obj.id,
        doc_type=doc_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        mime_type=file.mimetype or f"application/{ext}",
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha,
        is_valid_format=valid_magic,
        is_readable=ocr["is_readable"],
        readability_score=ocr["readability_score"],
        ocr_engine=ocr["ocr_engine"],
        ocr_status=ocr["ocr_status"],
        detected_doc_class=ocr["detected_doc_class"],
        extracted_text=ocr["extracted_text"],
        extracted_fields_json=json.dumps(ocr["extracted_fields"], ensure_ascii=False),
        expiry_date=ocr["expiry_date"],
        is_expired=ocr["is_expired"],
        is_duplicate=is_dup,
    )
    db.session.add(doc_rec)
    db.session.flush()
    log_audit("document_uploaded", user=user, application=app_obj, entity_type="document", entity_id=doc_rec.id,
              details={"doc_type": doc_type, "filename": orig_name, "sha256": sha[:16], "is_valid_format": valid_magic})
    log_audit("ocr_extracted", user=user, application=app_obj, entity_type="document", entity_id=doc_rec.id,
              details={"engine": ocr["ocr_engine"], "status": ocr["ocr_status"], "readability": ocr["readability_score"],
                       "fields_found": list(ocr["extracted_fields"].keys())})
    db.session.commit()
    return jsonify({"document": doc_rec.to_dict(), "ocr_notes": ocr.get("notes", [])}), 201


@applicant_api_bp.route("/api/applications/<int:app_id>/documents/<int:doc_id>/file", methods=["GET"])
@login_required
def api_serve_document_file(app_id, doc_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=False):
        return jsonify({"error": "Access denied."}), 403
    doc_rec = ApplicationDocument.query.filter_by(id=doc_id, application_id=app_obj.id).first_or_404()
    fp = Path(current_app.config["UPLOAD_DIR"]) / doc_rec.stored_filename
    if not fp.exists():
        return jsonify({"error": "Document file not found on storage."}), 404
    return send_file(fp, mimetype=doc_rec.mime_type, as_attachment=False, download_name=doc_rec.original_filename)


@applicant_api_bp.route("/api/applications/<int:app_id>/documents/<int:doc_id>/confirm-ocr", methods=["POST"])
@role_required("applicant")
def api_confirm_ocr(app_id, doc_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    doc_rec = ApplicationDocument.query.filter_by(id=doc_id, application_id=app_obj.id).first_or_404()
    data = request.get_json(silent=True) or {}
    confirmed = data.get("confirmed_fields")
    apply_to_form = bool(data.get("apply_to_form", False))
    if not isinstance(confirmed, dict):
        return jsonify({"error": "confirmed_fields dict required."}), 400

    cleaned = {safe_strip(k, 60): safe_strip(v, 300) for k, v in confirmed.items()}
    orig = doc_rec.extracted_fields()
    doc_rec.confirmed_fields_json = json.dumps(cleaned, ensure_ascii=False)
    doc_rec.applicant_confirmed_ocr = True

    # Smart Field Assistance: only copy into form when explicitly requested by applicant
    if apply_to_form:
        form = app_obj.form_data()
        allowed_fields = {f["name"] for f in app_obj.service.fields_schema()}
        for k, v in cleaned.items():
            if k in allowed_fields and v:
                prev = form.get(k, "")
                form[k] = v
                db.session.add(CorrectionHistory(
                    application_id=app_obj.id,
                    user_id=user.id,
                    field_name=k,
                    original_value=str(prev),
                    suggested_value=str(orig.get(k, "")),
                    confirmed_value=v,
                    action="smart_fill",
                    explicit_confirmation=True,
                ))
        app_obj.form_data_json = json.dumps(form, ensure_ascii=False)

    log_audit("ocr_confirmed_by_applicant", user=user, application=app_obj, entity_type="document", entity_id=doc_rec.id,
              original_value=orig, new_value=cleaned, details={"apply_to_form": apply_to_form})
    if ValidationRun.query.filter_by(application_id=app_obj.id).first() is not None:
        run_validation(app_obj, triggered_by=user, commit=False)
    db.session.commit()
    return jsonify({
        "document": doc_rec.to_dict(),
        "form_data": app_obj.form_data(),
        "application": _serialize_full_application(app_obj),
    })


@applicant_api_bp.route("/api/applications/<int:app_id>/documents/<int:doc_id>", methods=["DELETE"])
@role_required("applicant")
def api_delete_document(app_id, doc_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if app_obj.status in ("submitted", "under_review", "approved", "rejected"):
        return jsonify({"error": "Cannot delete documents after submission."}), 409
    doc_rec = ApplicationDocument.query.filter_by(id=doc_id, application_id=app_obj.id).first_or_404()
    fp = Path(current_app.config["UPLOAD_DIR"]) / doc_rec.stored_filename
    if fp.exists():
        try:
            fp.unlink()
        except Exception:
            pass
    log_audit("document_deleted", user=user, application=app_obj, entity_type="document", entity_id=doc_id,
              details={"filename": doc_rec.original_filename})
    db.session.delete(doc_rec)
    db.session.commit()
    return jsonify({"ok": True})


@applicant_api_bp.route("/api/demo/sample-pdf/<string:kind>", methods=["GET"])
def api_download_demo_pdf(kind):
    """Download synthetic demo PDFs for trying the OCR & validation flow."""
    if kind == "identity":
        data = generate_demo_identity_pdf("Rajesh K.", "2004-06-15")
        fname = "synthetic_identity_rajesh_K.pdf"
    elif kind == "income":
        data = generate_demo_income_pdf("Rajesh Kumar", "180000", "2025-03-31")
        fname = "synthetic_income_certificate.pdf"
    elif kind == "passbook":
        data = generate_demo_bank_passbook_pdf("Rajesh Kumar")
        fname = "synthetic_bank_passbook.pdf"
    else:
        return jsonify({"error": "Unknown sample document type."}), 404
    return send_file(BytesIO(data), mimetype="application/pdf", as_attachment=True, download_name=fname)


@applicant_api_bp.route("/api/demo/create-scholarship-draft", methods=["POST"])
@role_required("applicant")
def api_create_demo_scholarship():
    """Creates a fresh synthetic Scholarship Application draft with deliberate errors for the 11-step demo."""
    user = get_current_user()
    svc = Service.query.filter_by(code="scholarship").first()
    if not svc:
        return jsonify({"error": "Scholarship service not seeded."}), 500
    officer = _pick_officer(svc)
    ref_no = f"SS-DEMO-{uuid.uuid4().hex[:6].upper()}"
    app_obj = Application(
        reference_no=ref_no,
        applicant_id=user.id,
        service_id=svc.id,
        assigned_officer_id=officer.id if officer else None,
        status="draft",
        is_synthetic_demo=True,
        language_used=session.get("lang", "en"),
        form_data_json=json.dumps({
            "full_name": "Rajesh Kumar",
            "father_name": "Suresh Kumar",
            "date_of_birth": "15/06/2004",  # wrong format
            "email": "rajesh.demo@sevasetu.in",
            "phone": "9876543210",
            "address": "Plot 14, Secunderabad, Hyderabad",
            "pin_code": "500003",
            "institution_name": "",  # missing mandatory field
            "course_name": "B.Tech Computer Science",
            "annual_income": "180000",
            "category": "OBC",
            "id_document_number": "DEMO-ID-4521-9087",
        }),
        retention_expires_at=_utcnow() + timedelta(days=180),
    )
    db.session.add(app_obj)
    db.session.flush()

    db.session.add(BankingRecord(
        application_id=app_obj.id,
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
        consent_timestamp=_utcnow(),
        is_simulated_mode=True,
        verification_status="Verification Pending",
    ))

    upload_dir = Path(current_app.config["UPLOAD_DIR"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    for dtype, fname, pdf_bytes in [
        ("identity_proof", "synthetic_identity_rajesh.pdf", generate_demo_identity_pdf("Rajesh K.", "2004-06-15")),
        ("income_certificate", "synthetic_income_rajesh.pdf", generate_demo_income_pdf("Rajesh Kumar", "180000", "2025-03-31")),
        ("bank_passbook", "synthetic_passbook_rajesh.pdf", generate_demo_bank_passbook_pdf("Rajesh Kumar")),
    ]:
        stored = f"{uuid.uuid4().hex}_{fname}"
        fp = upload_dir / stored
        fp.write_bytes(pdf_bytes)
        ocr = process_document(fp, dtype)
        db.session.add(ApplicationDocument(
            application_id=app_obj.id,
            doc_type=dtype,
            original_filename=fname,
            stored_filename=stored,
            mime_type="application/pdf",
            file_size_bytes=len(pdf_bytes),
            sha256_hash=compute_sha256(fp),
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
    run_validation(app_obj, triggered_by=user, commit=False)
    log_audit("demo_scholarship_created", user=user, application=app_obj, details={"synthetic": True})
    db.session.commit()
    return jsonify({"application_id": app_obj.id, "reference_no": app_obj.reference_no, "redirect": f"/applications/{app_obj.id}"}), 201


# ---------------------------------------------------------------------------
# Hybrid Validation & Applicant-Controlled Correction Assistant
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications/<int:app_id>/validate", methods=["POST"])
@role_required("applicant", "admin")
def api_run_validation(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if user.role == "applicant" and app_obj.applicant_id != user.id:
        return jsonify({"error": "Access denied."}), 403
    run = run_validation(app_obj, triggered_by=user, commit=False)
    log_audit(
        "validation_executed",
        user=user,
        application=app_obj,
        entity_type="validation_run",
        entity_id=run.id,
        details={
            "run_number": run.run_number,
            "readiness_score": run.readiness_score,
            "total_issues": run.total_issues,
            "critical": run.critical_count,
            "errors": run.error_count,
            "warnings": run.warning_count,
        },
    )
    db.session.commit()
    return jsonify({
        "run": run.to_dict(session.get("lang", "en")),
        "application": _serialize_full_application(app_obj),
    })


@applicant_api_bp.route("/api/applications/<int:app_id>/issues/<int:issue_id>/respond", methods=["POST"])
@role_required("applicant")
def api_respond_to_issue(app_id, issue_id):
    """Applicant-controlled correction: accept, reject (keep original), or edit manually.
    Requires explicit_confirmation=true and NEVER silently modifies records.
    """
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if app_obj.status in ("submitted", "under_review", "approved", "rejected"):
        return jsonify({"error": "Cannot modify submitted applications."}), 409

    issue = ValidationIssue.query.filter_by(id=issue_id, application_id=app_obj.id).first_or_404()
    data = request.get_json(silent=True) or {}
    action = data.get("action")  # accepted | rejected | edited
    explicit = bool(data.get("explicit_confirmation", False))
    new_value = safe_strip(data.get("value", ""), 500)

    if action not in ("accepted", "rejected", "edited"):
        return jsonify({"error": "Action must be 'accepted', 'rejected', or 'edited'."}), 400
    if not explicit:
        return jsonify({"error": "Explicit applicant confirmation is required before applying or dismissing a correction."}), 400

    form = app_obj.form_data()
    orig_val = form.get(issue.field_name, issue.entered_value or "")
    confirmed_val = orig_val

    if action == "accepted":
        confirmed_val = issue.suggestion_en or issue.extracted_value or orig_val
        if not issue.field_name.startswith("document:") and issue.field_name not in ("application", "banking_details"):
            form[issue.field_name] = confirmed_val
            app_obj.form_data_json = json.dumps(form, ensure_ascii=False)
        issue.resolution_status = "accepted"
    elif action == "edited":
        if new_value == "":
            return jsonify({"error": "Please enter a value when editing manually."}), 400
        confirmed_val = new_value
        if issue.field_name == "branch_name" and app_obj.banking:
            app_obj.banking.branch_name = confirmed_val
        elif issue.field_name == "account_holder_name" and app_obj.banking:
            app_obj.banking.account_holder_name = confirmed_val
        elif issue.field_name == "bank_name" and app_obj.banking:
            app_obj.banking.bank_name = confirmed_val
        elif issue.field_name == "ifsc_code" and app_obj.banking:
            app_obj.banking.ifsc_code = confirmed_val.upper()
        elif not issue.field_name.startswith("document:") and issue.field_name not in ("application", "banking_details"):
            form[issue.field_name] = confirmed_val
            app_obj.form_data_json = json.dumps(form, ensure_ascii=False)
        issue.resolution_status = "edited"
    else:
        issue.resolution_status = "rejected"

    issue.applicant_confirmed_value = confirmed_val
    issue.resolved_at = _utcnow()

    hist = CorrectionHistory(
        application_id=app_obj.id,
        issue_id=issue.id,
        user_id=user.id,
        field_name=issue.field_name,
        original_value=str(orig_val),
        suggested_value=str(issue.suggestion_en or ""),
        confirmed_value=str(confirmed_val),
        action=action,
        explicit_confirmation=True,
    )
    db.session.add(hist)
    log_audit(
        f"correction_{action}",
        user=user,
        application=app_obj,
        entity_type="validation_issue",
        entity_id=issue.id,
        original_value=str(orig_val),
        new_value=str(confirmed_val),
        details={"field": issue.field_name, "rule_code": issue.rule_code, "explicit_confirmation": True},
    )
    run_validation(app_obj, triggered_by=user, commit=False)
    db.session.commit()
    return jsonify({
        "issue": issue.to_dict(session.get("lang", "en")),
        "correction": hist.to_dict(),
        "form_data": app_obj.form_data(),
        "application": _serialize_full_application(app_obj),
    })


# ---------------------------------------------------------------------------
# Banking Validation & External Verification Module
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications/<int:app_id>/banking", methods=["POST"])
@role_required("applicant")
def api_save_and_validate_banking(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if not app_obj.service.requires_banking:
        return jsonify({"error": "This service does not require banking information."}), 400

    data = request.get_json(silent=True) or {}
    # Security guard: refuse prohibited credentials if ever sent
    for bad in ("atm_pin", "upi_pin", "cvv", "otp", "netbanking_password", "pin"):
        if data.get(bad):
            return jsonify({"error": f"Security Policy: Never submit {bad.upper()} to SevaSetu AI."}), 400

    holder = safe_strip(data.get("account_holder_name"), 140)
    bank_name = safe_strip(data.get("bank_name"), 140)
    branch_name = safe_strip(data.get("branch_name"), 140)
    raw_acc = re.sub(r"\s+", "", safe_strip(data.get("account_number"), 30))
    raw_confirm = re.sub(r"\s+", "", safe_strip(data.get("confirm_account_number"), 30))
    ifsc = safe_strip(data.get("ifsc_code"), 11).upper()
    acc_type = safe_strip(data.get("account_type"), 30)
    consent = bool(data.get("consent_given", False))

    brec = app_obj.banking
    if not brec:
        brec = BankingRecord(application_id=app_obj.id)
        db.session.add(brec)
        db.session.flush()

    existing_plain = decrypt_value(brec.account_number_encrypted) if brec.account_number_encrypted else ""
    acc_to_check = raw_acc or existing_plain
    confirm_to_check = raw_confirm if raw_acc else (raw_confirm or (existing_plain if brec.confirm_matched else ""))

    # Extract OCR passbook fields if present
    ocr_bank = {}
    for d in app_obj.documents:
        if d.doc_type == "bank_passbook" or d.detected_doc_class == "bank_passbook":
            ocr_bank.update(d.extracted_fields())
            ocr_bank.update(d.confirmed_fields() or {})

    result = validate_banking_details(
        account_holder_name=holder,
        applicant_name=str(app_obj.form_data().get("full_name") or ""),
        bank_name=bank_name,
        branch_name=branch_name,
        account_number=acc_to_check,
        confirm_account_number=confirm_to_check,
        ifsc_code=ifsc,
        account_type=acc_type,
        ocr_bank_fields=ocr_bank,
        has_existing_encrypted_account=bool(existing_plain),
    )

    brec.account_holder_name = holder
    brec.bank_name = bank_name or (result["ifsc_reference"]["bank_name"] if result["ifsc_reference"] else "")
    brec.branch_name = branch_name
    if raw_acc:
        brec.account_number_encrypted = encrypt_value(raw_acc)
        brec.account_number_masked = mask_account_number(raw_acc)
        brec.account_number_last4 = raw_acc[-4:] if len(raw_acc) >= 4 else raw_acc
    brec.confirm_matched = result["confirm_matched"]
    brec.ifsc_code = ifsc
    brec.account_type = acc_type
    brec.basic_format_status = result["basic_format_status"]
    brec.name_match_score = result["name_match_score"]
    brec.name_match_status = result["name_match_status"]
    if brec.verification_status != "Verified by Authorised Provider":
        brec.verification_status = result["recommended_status"]
    brec.is_simulated_mode = not is_sandbox_configured()

    if consent and not brec.consent_given:
        brec.consent_given = True
        brec.consent_timestamp = _utcnow()
        db.session.add(ConsentRecord(
            user_id=user.id,
            application_id=app_obj.id,
            consent_type="bank_verification",
            consent_text="Applicant consents to encrypted storage and optional authorised verification of bank details.",
            granted=True,
        ))

    log_audit(
        "banking_validated",
        user=user,
        application=app_obj,
        entity_type="banking_record",
        entity_id=brec.id,
        details={
            "masked_account": brec.account_number_masked,
            "ifsc": ifsc,
            "basic_format_status": result["basic_format_status"],
            "name_match_status": result["name_match_status"],
            "issue_count": len(result["issues"]),
        },
    )
    db.session.commit()
    return jsonify({"banking": brec.to_dict(), "validation": result})


@applicant_api_bp.route("/api/applications/<int:app_id>/banking/verify-external", methods=["POST"])
@role_required("applicant")
def api_verify_bank_external(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    brec = app_obj.banking
    if not brec or not brec.account_number_encrypted:
        return jsonify({"error": "Save valid banking details before requesting verification."}), 400

    data = request.get_json(silent=True) or {}
    consent = bool(data.get("consent_given", brec.consent_given))
    simulate_outcome = data.get("simulate_outcome", "auto")  # auto | fail | timeout (simulated mode only)
    if simulate_outcome not in ("auto", "fail", "timeout"):
        simulate_outcome = "auto"

    if consent and not brec.consent_given:
        brec.consent_given = True
        brec.consent_timestamp = _utcnow()
        db.session.add(ConsentRecord(
            user_id=user.id,
            application_id=app_obj.id,
            consent_type="bank_external_verification",
            consent_text="Applicant explicitly consented to bank verification request.",
            granted=True,
        ))

    plain_acc = decrypt_value(brec.account_number_encrypted) or ""
    resp = verify_bank_account_external(
        account_holder_name=brec.account_holder_name or "",
        account_number=plain_acc,
        ifsc_code=brec.ifsc_code or "",
        reference_name=str(app_obj.form_data().get("full_name") or ""),
        consent_given=consent,
        simulate_outcome=simulate_outcome,
    )

    brec.is_simulated_mode = resp["is_simulated_mode"]
    brec.provider_name = resp["provider_name"]
    brec.verification_reference_id = resp["reference_id"]
    brec.verification_status = resp["status"]
    brec.provider_response_json = json.dumps(resp["raw_response"])
    if resp["ok"]:
        brec.verified_at = _utcnow()

    vlog = BankVerificationLog(
        application_id=app_obj.id,
        banking_record_id=brec.id,
        requested_by=user.id,
        mode="simulated" if resp["is_simulated_mode"] else "sandbox",
        reference_id=resp["reference_id"],
        status=resp["status"],
        name_match_score=resp["name_match_score"],
        error_message=resp["error_message"],
        response_json=json.dumps(resp["raw_response"]),
    )
    db.session.add(vlog)
    log_audit(
        "banking_external_verification_requested",
        user=user,
        application=app_obj,
        entity_type="banking_record",
        entity_id=brec.id,
        details={
            "mode": vlog.mode,
            "reference_id": resp["reference_id"],
            "status": resp["status"],
            "error": resp["error_message"],
        },
    )
    db.session.commit()
    return jsonify({"banking": brec.to_dict(), "result": resp, "log": vlog.to_dict()})


# ---------------------------------------------------------------------------
# Optional Payment Gateway (Razorpay Test Mode)
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications/<int:app_id>/payments/initiate", methods=["POST"])
@role_required("applicant")
def api_initiate_payment(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if not app_obj.service.has_application_fee or app_obj.service.fee_amount_inr <= 0:
        return jsonify({"error": "This service does not require an application fee."}), 400

    data = request.get_json(silent=True) or {}
    idemp_key = safe_strip(data.get("idempotency_key"), 120) or f"PAY-{app_obj.id}-{uuid.uuid4().hex[:12]}"

    # Idempotency check prevents duplicate transactions
    existing = PaymentTransaction.query.filter_by(idempotency_key=idemp_key).first()
    if existing:
        return jsonify({"transaction": existing.to_dict(), "idempotent_replay": True, "razorpay_configured": is_razorpay_configured()})

    # Prevent paying twice if already paid
    already_paid = PaymentTransaction.query.filter_by(application_id=app_obj.id, status="paid").first()
    if already_paid:
        return jsonify({"error": "Application fee has already been paid.", "transaction": already_paid.to_dict()}), 409

    receipt_no = f"RCPT-{app_obj.reference_no}-{uuid.uuid4().hex[:4].upper()}"
    order = create_payment_order(
        app_obj.service.fee_amount_inr,
        receipt_no,
        {"application_ref": app_obj.reference_no, "service": app_obj.service.code},
    )
    if not order["ok"]:
        return jsonify({"error": order.get("error", "Unable to initiate payment.")}), 502

    tx = PaymentTransaction(
        application_id=app_obj.id,
        user_id=user.id,
        service_id=app_obj.service_id,
        idempotency_key=idemp_key,
        gateway=order["gateway"],
        is_simulated=order["is_simulated"],
        razorpay_order_id=order["order_id"],
        amount_inr=float(app_obj.service.fee_amount_inr),
        currency="INR",
        status="pending",
        receipt_no=receipt_no,
    )
    db.session.add(tx)
    db.session.flush()
    log_audit("payment_initiated", user=user, application=app_obj, entity_type="payment", entity_id=tx.id,
              details={"order_id": tx.razorpay_order_id, "amount_inr": tx.amount_inr, "simulated": tx.is_simulated})
    db.session.commit()
    return jsonify({
        "transaction": tx.to_dict(),
        "checkout": {
            "key_id": order["key_id"],
            "order_id": order["order_id"],
            "amount_paise": order["amount_paise"],
            "currency": "INR",
            "is_simulated": order["is_simulated"],
        },
        "razorpay_configured": is_razorpay_configured(),
    }), 201


@applicant_api_bp.route("/api/applications/<int:app_id>/payments/verify", methods=["POST"])
@role_required("applicant")
def api_verify_payment(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403

    data = request.get_json(silent=True) or {}
    order_id = safe_strip(data.get("razorpay_order_id"), 100)
    payment_id = safe_strip(data.get("razorpay_payment_id"), 100)
    signature = safe_strip(data.get("razorpay_signature"), 200)
    outcome = data.get("outcome", "paid")  # paid | failed | cancelled (simulated mode only)

    tx = PaymentTransaction.query.filter_by(application_id=app_obj.id, razorpay_order_id=order_id).first()
    if not tx:
        return jsonify({"error": "Payment transaction not found."}), 404
    if tx.status == "paid":
        return jsonify({"transaction": tx.to_dict(), "already_verified": True})

    if not tx.is_simulated:
        if not verify_checkout_signature(order_id, payment_id, signature):
            tx.status = "failed"
            tx.failure_reason = "Server-side HMAC signature verification failed."
            log_audit("payment_signature_failed", user=user, application=app_obj, entity_type="payment", entity_id=tx.id)
            db.session.commit()
            return jsonify({"error": "Payment signature verification failed.", "transaction": tx.to_dict()}), 400
        tx.razorpay_payment_id = payment_id
        tx.signature_verified = True
        tx.status = "paid"
    else:
        # Clearly labelled simulated test checkout outcome
        if outcome == "failed":
            tx.status = "failed"
            tx.failure_reason = "Simulated payment failure in demo test mode."
        elif outcome == "cancelled":
            tx.status = "cancelled"
            tx.failure_reason = "Payment cancelled by applicant in demo test mode."
        else:
            tx.razorpay_payment_id = payment_id or f"pay_SIM_{uuid.uuid4().hex[:12]}"
            tx.signature_verified = False  # Honestly never claim real HMAC signature when simulated!
            tx.status = "paid"
            tx.metadata_json = json.dumps({"simulated_notice": "Simulated test checkout only — no real charge occurred."})

    log_audit(f"payment_{tx.status}", user=user, application=app_obj, entity_type="payment", entity_id=tx.id,
              details={"order_id": tx.razorpay_order_id, "payment_id": tx.razorpay_payment_id, "simulated": tx.is_simulated})
    db.session.commit()
    return jsonify({"transaction": tx.to_dict()})


# ---------------------------------------------------------------------------
# Submit Application (Requires Explicit Validation Acknowledgement)
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications/<int:app_id>/submit", methods=["POST"])
@role_required("applicant")
def api_submit_application(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=True):
        return jsonify({"error": "Access denied."}), 403
    if app_obj.status in ("submitted", "under_review", "approved", "rejected"):
        return jsonify({"error": "Application has already been submitted."}), 409

    data = request.get_json(silent=True) or {}
    ack = bool(data.get("acknowledge_validation", False))
    if not ack:
        return jsonify({"error": "You must explicitly acknowledge the validation report before submitting."}), 400

    # Ensure at least one validation run exists
    latest_run = ValidationRun.query.filter_by(application_id=app_obj.id).order_by(ValidationRun.run_number.desc()).first()
    if not latest_run:
        latest_run = run_validation(app_obj, triggered_by=user, commit=False)

    app_obj.validation_acknowledged = True
    app_obj.acknowledged_at = _utcnow()
    app_obj.submitted_at = _utcnow()
    app_obj.status = "submitted"
    if not app_obj.assigned_officer_id:
        officer = _pick_officer(app_obj.service)
        app_obj.assigned_officer_id = officer.id if officer else None

    log_audit(
        "application_submitted",
        user=user,
        application=app_obj,
        entity_type="application",
        entity_id=app_obj.id,
        details={
            "readiness_score": app_obj.readiness_score,
            "remaining_issues": latest_run.total_issues,
            "acknowledged": True,
            "note": "Readiness is NOT official approval; routed to government officer.",
        },
    )
    notify_user(
        user.id,
        "Application Submitted for Officer Review",
        f"Your application {app_obj.reference_no} has been submitted. Final decisions remain with the assigned government officer.",
        title_hi="आवेदन अधिकारी समीक्षा हेतु जमा किया गया",
        message_hi=f"आपका आवेदन {app_obj.reference_no} जमा हो गया है। अंतिम निर्णय सरकारी अधिकारी द्वारा लिया जाएगा।",
        title_te="దరఖాస్తు అధికారి సమీక్ష కోసం సమర్పించబడింది",
        message_te=f"మీ దరఖాస్తు {app_obj.reference_no} సమర్పించబడింది. తుది నిర్ణయం ప్రభుత్వ అధికారి తీసుకుంటారు.",
        application_id=app_obj.id,
        level="success",
    )
    if app_obj.assigned_officer_id:
        notify_user(
            app_obj.assigned_officer_id,
            "New Application Assigned",
            f"Application {app_obj.reference_no} ({app_obj.service.name_en}) is ready for your review.",
            application_id=app_obj.id,
            level="info",
        )
    db.session.commit()
    return jsonify({"application": _serialize_full_application(app_obj)})


# ---------------------------------------------------------------------------
# Download Validation Report PDF
# ---------------------------------------------------------------------------
@applicant_api_bp.route("/api/applications/<int:app_id>/report.pdf", methods=["GET"])
@login_required
def api_download_validation_pdf(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if not _check_app_access(app_obj, user, write=False):
        return jsonify({"error": "Access denied."}), 403
    runs = ValidationRun.query.filter_by(application_id=app_obj.id).order_by(ValidationRun.run_number.asc()).all()
    initial_run = runs[0] if runs else None
    latest_run = runs[-1] if runs else None
    corrections = CorrectionHistory.query.filter_by(application_id=app_obj.id).order_by(CorrectionHistory.created_at.desc()).all()
    payments = PaymentTransaction.query.filter_by(application_id=app_obj.id).order_by(PaymentTransaction.created_at.desc()).all()
    pdf_bytes = generate_application_validation_pdf(app_obj, latest_run, initial_run, corrections, app_obj.banking, payments)
    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"SevaSetu_Report_{app_obj.reference_no}.pdf",
    )


def _serialize_full_application(app_obj: Application) -> dict:
    lang = session.get("lang", "en")
    runs = ValidationRun.query.filter_by(application_id=app_obj.id).order_by(ValidationRun.run_number.asc()).all()
    initial_run = runs[0] if runs else None
    latest_run = runs[-1] if runs else None
    corrections = CorrectionHistory.query.filter_by(application_id=app_obj.id).order_by(CorrectionHistory.created_at.desc()).all()
    payments = PaymentTransaction.query.filter_by(application_id=app_obj.id).order_by(PaymentTransaction.created_at.desc()).all()
    bank_logs = BankVerificationLog.query.filter_by(application_id=app_obj.id).order_by(BankVerificationLog.created_at.desc()).all()
    audits = AuditLog.query.filter_by(application_id=app_obj.id).order_by(AuditLog.timestamp.desc()).limit(40).all()

    data = app_obj.to_summary(lang)
    data.update({
        "service": app_obj.service.to_dict(lang),
        "form_data": app_obj.form_data(),
        "readiness_breakdown": app_obj.readiness_breakdown(),
        "duplicate_matches": app_obj.duplicate_matches(),
        "officer_remarks": app_obj.officer_remarks or "",
        "documents": [d.to_dict() for d in app_obj.documents],
        "banking": app_obj.banking.to_dict() if app_obj.banking else None,
        "banking_logs": [bl.to_dict() for bl in bank_logs],
        "payments": [p.to_dict() for p in payments],
        "corrections": [c.to_dict() for c in corrections],
        "initial_run": initial_run.to_dict(lang, include_issues=False) if initial_run else None,
        "latest_run": latest_run.to_dict(lang, include_issues=True) if latest_run else None,
        "validation_runs": [r.to_dict(lang, include_issues=False) for r in runs],
        "audit_trail": [a.to_dict() for a in audits],
        "bank_sandbox_configured": is_sandbox_configured(),
        "razorpay_configured": is_razorpay_configured(),
    })
    return data
