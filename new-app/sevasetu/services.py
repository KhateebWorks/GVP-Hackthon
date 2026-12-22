"""Shared application orchestration service for both Web Routes and REST API."""
import os
import secrets
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app
from werkzeug.utils import secure_filename

from sevasetu.engine.comparator import run_cross_verification
from sevasetu.engine.doc_processor import ALLOWED_MIME_EXTENSIONS, process_document, sha256_file
from sevasetu.engine.report_pdf import generate_validation_pdf
from sevasetu.engine.scorer import calculate_readiness_score
from sevasetu.engine.semantic_mapper import SemanticFieldMapper
from sevasetu.engine.validator import mask_account_number, validate_application_fields
from sevasetu.models import (
    Application,
    ApplicationFieldValue,
    ApplicationReport,
    AuditLog,
    CorrectionHistory,
    CorrectionSuggestion,
    ExtractedDocumentData,
    FieldComparison,
    UploadedDocument,
    ValidationResult,
    ValidationSession,
    db,
)


def log_audit(
    event_type: str,
    summary: str,
    user=None,
    application: Application | None = None,
    rule_version: int | None = None,
    metadata: dict | None = None,
) -> None:
    """Append an immutable audit trail entry without storing sensitive document contents."""
    db.session.add(AuditLog(
        application_id=application.id if application else None,
        application_ref=application.reference_number if application else None,
        user_id=user.id if user else None,
        actor_role=(user.role.name if user and user.role else "system"),
        event_type=event_type,
        rule_version_number=rule_version or (application.rule_version_number if application else None),
        summary=summary[:500],
        metadata_json=metadata or {},
    ))


def generate_reference_number() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    token = secrets.token_hex(3).upper()
    return f"SS-{stamp}-{token}"


def create_application(user, service, initial_values: dict[str, str] | None = None) -> Application:
    latest_ver = service.versions[0] if service.versions else None
    app_obj = Application(
        reference_number=generate_reference_number(),
        user_id=user.id,
        service_id=service.id,
        service_version_id=latest_ver.id if latest_ver else None,
        rule_version_number=service.current_version,
        status="draft",
    )
    db.session.add(app_obj)
    db.session.flush()

    if initial_values:
        save_application_values(app_obj, initial_values)

    log_audit("application_created", f"Created draft application for {service.name}.", user=user, application=app_obj)
    db.session.commit()
    return app_obj


def save_application_values(app_obj: Application, values: dict[str, str]) -> None:
    allowed_keys = {f.field_key for f in app_obj.service.fields}
    existing = {fv.field_key: fv for fv in app_obj.field_values}
    for k, v in values.items():
        if k not in allowed_keys:
            continue
        cleaned = str(v).strip() if v is not None else ""
        if k in existing:
            existing[k].value = cleaned
        else:
            db.session.add(ApplicationFieldValue(application_id=app_obj.id, field_key=k, value=cleaned))


def handle_document_upload(app_obj: Application, user, file_storage, doc_type: str) -> tuple[UploadedDocument | None, str | None]:
    """Validate, securely store, quality-check, and extract fields from an uploaded file."""
    if not file_storage or not file_storage.filename:
        return None, "No file selected."
    orig_name = secure_filename(file_storage.filename)
    if "." not in orig_name:
        return None, "File must have a valid extension (PDF, JPG, JPEG, or PNG)."
    ext = orig_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_MIME_EXTENSIONS:
        return None, f"Unsupported file format '.{ext}'. Allowed: PDF, JPG, JPEG, PNG."

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / str(app_obj.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    full_path = upload_dir / stored_name
    file_storage.save(str(full_path))

    size_bytes = full_path.stat().st_size
    if size_bytes == 0:
        full_path.unlink(missing_ok=True)
        return None, "Uploaded file is empty."

    digest = sha256_file(str(full_path))
    doc_record = UploadedDocument(
        application_id=app_obj.id,
        doc_type=doc_type,
        original_filename=orig_name,
        stored_filename=stored_name,
        mime_type=ALLOWED_MIME_EXTENSIONS[ext],
        file_size_bytes=size_bytes,
        file_sha256=digest,
    )
    db.session.add(doc_record)
    db.session.flush()

    # Reuse OCR extraction if exact same SHA-256 already processed in this app
    prev_same = (
        UploadedDocument.query.filter_by(application_id=app_obj.id, file_sha256=digest, is_processed=True)
        .filter(UploadedDocument.id != doc_record.id)
        .first()
    )
    if prev_same:
        doc_record.page_count = prev_same.page_count
        doc_record.quality_status = prev_same.quality_status
        doc_record.quality_score = prev_same.quality_score
        doc_record.quality_issues_json = prev_same.quality_issues_json
        doc_record.ocr_engine = f"{prev_same.ocr_engine} (cached)"
        doc_record.ocr_confidence = prev_same.ocr_confidence
        doc_record.raw_text = prev_same.raw_text
        doc_record.is_processed = True
        for item in prev_same.extracted_items:
            db.session.add(ExtractedDocumentData(
                document_id=doc_record.id,
                original_label=item.original_label,
                canonical_key=item.canonical_key,
                extracted_value=item.extracted_value,
                confidence=item.confidence,
                mapping_status=item.mapping_status,
                alias_version=item.alias_version,
                needs_manual_review=item.needs_manual_review,
            ))
    else:
        processed = process_document(
            file_path=str(full_path),
            ext=ext,
            service_id=app_obj.service_id,
            doc_type=doc_type,
            tesseract_cmd=current_app.config.get("TESSERACT_CMD", ""),
        )
        doc_record.page_count = processed.page_count
        doc_record.quality_status = processed.quality_status
        doc_record.quality_score = processed.quality_score
        doc_record.quality_issues_json = processed.quality_issues
        doc_record.ocr_engine = processed.ocr_engine
        doc_record.ocr_confidence = processed.ocr_confidence
        doc_record.raw_text = processed.raw_text
        doc_record.is_processed = True

        for ef in processed.extracted_fields:
            db.session.add(ExtractedDocumentData(
                document_id=doc_record.id,
                original_label=ef.original_label,
                canonical_key=ef.canonical_key,
                extracted_value=ef.value,
                confidence=ef.confidence,
                mapping_status=ef.mapping_status,
                alias_version=ef.alias_version,
                needs_manual_review=ef.needs_manual_review,
            ))

    log_audit(
        "document_uploaded",
        f"Uploaded {doc_type} document ({orig_name}) — quality: {doc_record.quality_status}.",
        user=user,
        application=app_obj,
        metadata={"doc_type": doc_type, "quality_status": doc_record.quality_status, "size_bytes": size_bytes},
    )
    db.session.commit()
    return doc_record, None


def delete_uploaded_document(app_obj: Application, doc: UploadedDocument, user) -> None:
    file_path = Path(current_app.config["UPLOAD_FOLDER"]) / str(app_obj.id) / doc.stored_filename
    if file_path.exists():
        file_path.unlink(missing_ok=True)
    log_audit("document_deleted", f"Deleted document {doc.doc_type} ({doc.original_filename}).", user=user, application=app_obj)
    db.session.delete(doc)
    db.session.commit()


def run_validation(app_obj: Application, user=None) -> ValidationSession:
    """Execute full deterministic validation + semantic cross-verification + scoring."""
    values = app_obj.values_dict()
    docs = UploadedDocument.query.filter_by(application_id=app_obj.id).all()
    mapper = SemanticFieldMapper(service_id=app_obj.service_id)

    field_findings = validate_application_fields(app_obj.service, values)

    # Document checklist findings
    uploaded_types = {d.doc_type for d in docs}
    doc_findings = []
    for req in app_obj.service.doc_requirements:
        if req.doc_type not in uploaded_types:
            doc_findings.append({
                "field_key": req.doc_type,
                "canonical_key": None,
                "category": "document",
                "status": "missing",
                "severity": "critical" if req.is_mandatory else "low",
                "title": f"{'Missing Mandatory' if req.is_mandatory else 'Optional'} Document: {req.display_name}",
                "message": f"{req.display_name} has not been uploaded yet.",
                "explanation": req.description or "Required by service configuration for cross-verification.",
                "recommended_action": f"Upload a clear {req.allowed_formats.upper()} copy of your {req.display_name}.",
                "evidence": {"doc_type": req.doc_type, "mandatory": req.is_mandatory},
            })

    for d in docs:
        if d.quality_status in ("poor", "corrupt", "warning"):
            doc_findings.append({
                "field_key": d.doc_type,
                "canonical_key": None,
                "category": "document",
                "status": "warning" if d.quality_status == "warning" else "invalid",
                "severity": "high" if d.quality_status in ("poor", "corrupt") else "medium",
                "title": f"Document Quality Alert: {d.original_filename}",
                "message": " ".join(d.quality_issues_json or ["Quality check flagged issues."]),
                "explanation": "Poor image quality or missing text layer reduces extraction accuracy.",
                "recommended_action": "Upload a clearer, well-lit scan or text-searchable PDF.",
                "evidence": {"quality_score": d.quality_score, "ocr_confidence": d.ocr_confidence},
            })

    cross = run_cross_verification(app_obj.service, values, docs)
    all_results = field_findings + doc_findings + cross["validation_results"]

    # Sort issues by priority (critical -> high -> medium -> low -> info)
    sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
    all_results.sort(key=lambda r: (0 if r["status"] != "valid" else 1, sev_order.get(r["severity"], 5)))

    score, category, breakdown = calculate_readiness_score(
        app_obj.service, field_findings, app_obj.service.doc_requirements, docs, cross["comparisons"]
    )

    non_valid = [r for r in all_results if r["status"] != "valid"]
    summary = {
        "total_checks": len(all_results),
        "passed": len(all_results) - len(non_valid),
        "critical": sum(1 for r in non_valid if r["severity"] == "critical"),
        "high": sum(1 for r in non_valid if r["severity"] == "high"),
        "medium": sum(1 for r in non_valid if r["severity"] == "medium"),
        "mismatches": sum(1 for c in cross["comparisons"] if c["result"] == "mismatch"),
        "reviews": sum(1 for c in cross["comparisons"] if c["result"] == "review"),
        "matches": sum(1 for c in cross["comparisons"] if c["result"] == "match"),
    }

    session_obj = ValidationSession(
        application_id=app_obj.id,
        rule_version_number=app_obj.rule_version_number,
        alias_version_number=mapper.alias_version,
        readiness_score=score,
        readiness_category=category,
        score_breakdown_json=breakdown,
        summary_json=summary,
        triggered_by=user.id if user else None,
    )
    db.session.add(session_obj)
    db.session.flush()

    for r in all_results:
        db.session.add(ValidationResult(
            session_id=session_obj.id,
            field_key=r.get("field_key"),
            canonical_key=r.get("canonical_key"),
            category=r["category"],
            status=r["status"],
            severity=r["severity"],
            title=r["title"],
            message=r["message"],
            explanation=r.get("explanation"),
            recommended_action=r.get("recommended_action"),
            evidence_json=r.get("evidence"),
        ))

    for c in cross["comparisons"]:
        db.session.add(FieldComparison(
            session_id=session_obj.id,
            comparison_type=c["comparison_type"],
            canonical_key=c["canonical_key"],
            source_a_name=c["source_a_name"],
            source_a_label=c["source_a_label"],
            source_a_value=c["source_a_value"],
            source_b_name=c["source_b_name"],
            source_b_label=c["source_b_label"],
            source_b_value=c["source_b_value"],
            result=c["result"],
            similarity_score=c.get("similarity_score"),
            mapping_confidence=c["mapping_confidence"],
            alias_version=c["alias_version"],
            explanation=c.get("explanation"),
            recommended_action=c.get("recommended_action"),
        ))

    # Avoid re-creating a suggestion for a field/value the user already explicitly rejected
    rejected_pairs = {
        (h.field_key, (h.updated_value or "").strip())
        for h in app_obj.correction_history
        if h.decision == "rejected"
    }
    for s in cross["suggestions"]:
        if (s["field_key"], (s["current_value"] or "").strip()) in rejected_pairs:
            continue
        db.session.add(CorrectionSuggestion(
            application_id=app_obj.id,
            session_id=session_obj.id,
            field_key=s["field_key"],
            canonical_key=s["canonical_key"],
            current_value=mask_account_number(s["current_value"]) if s["field_key"] == "account_number" else s["current_value"],
            suggested_value=s["suggested_value"],
            source_document=s["source_document"],
            error_type=s["error_type"],
            severity=s["severity"],
            reason=s["reason"],
            recommended_action=s["recommended_action"],
            decision="pending",
        ))

    app_obj.readiness_score = score
    app_obj.readiness_category = category
    app_obj.last_validated_at = datetime.now(timezone.utc)
    app_obj.status = "ready" if score >= 90 else ("needs_attention" if score < 70 else "validated")

    log_audit(
        "validation_executed",
        f"Validation completed — Readiness Score: {score}/100 ({category}).",
        user=user,
        application=app_obj,
        metadata=summary,
    )
    db.session.commit()
    return session_obj


def apply_correction_decision(app_obj: Application, suggestion: CorrectionSuggestion, decision: str, user, manual_value: str | None = None) -> ValidationSession | None:
    """Apply user decision (accepted | rejected | manual_review) — NEVER auto-modifies official documents."""
    current_vals = app_obj.values_dict()
    prev_val = current_vals.get(suggestion.field_key, "")
    now = datetime.now(timezone.utc)

    if decision == "accepted":
        new_val = suggestion.suggested_value or ""
        save_application_values(app_obj, {suggestion.field_key: new_val})
        suggestion.decision = "accepted"
        suggestion.decided_at = now
        notes = f"User accepted suggested value from {suggestion.source_document}."
    elif decision == "rejected":
        new_val = prev_val
        suggestion.decision = "rejected"
        suggestion.decided_at = now
        notes = "User chose to keep existing application value."
    elif decision == "manual_review":
        new_val = (manual_value or "").strip() if manual_value is not None else prev_val
        save_application_values(app_obj, {suggestion.field_key: new_val})
        suggestion.decision = "manual_review"
        suggestion.decided_at = now
        notes = "User manually edited value after review."
    else:
        return None

    db.session.add(CorrectionHistory(
        application_id=app_obj.id,
        suggestion_id=suggestion.id,
        field_key=suggestion.field_key,
        previous_value=mask_account_number(prev_val) if suggestion.field_key == "account_number" else prev_val,
        updated_value=mask_account_number(new_val) if suggestion.field_key == "account_number" else new_val,
        source_of_suggestion=suggestion.source_document,
        decision=decision,
        user_id=user.id if user else None,
        notes=notes,
    ))
    log_audit(
        f"correction_{decision}",
        f"Correction {decision} for field '{suggestion.field_key}'.",
        user=user,
        application=app_obj,
        metadata={"field_key": suggestion.field_key, "decision": decision},
    )
    db.session.commit()

    # Revalidate after accepted or manual edit
    if decision in ("accepted", "manual_review"):
        return run_validation(app_obj, user=user)
    return app_obj.sessions[0] if app_obj.sessions else None


def create_pdf_report(app_obj: Application, user) -> ApplicationReport:
    session_obj = app_obj.sessions[0] if app_obj.sessions else run_validation(app_obj, user=user)
    report_number = f"RPT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
    out_path = str(Path(current_app.config["REPORT_FOLDER"]) / f"{report_number}.pdf")
    generate_validation_pdf(app_obj, session_obj, report_number, out_path)

    report = ApplicationReport(
        application_id=app_obj.id,
        session_id=session_obj.id,
        report_number=report_number,
        file_path=out_path,
        readiness_score=session_obj.readiness_score,
        created_by=user.id if user else None,
    )
    db.session.add(report)
    log_audit("report_generated", f"Generated PDF report {report_number}.", user=user, application=app_obj)
    db.session.commit()
    return report
