"""REST API v1 Blueprint for SevaSetu AI."""
from flask import Blueprint, jsonify, request
from flask_login import current_user, login_required

from sevasetu.engine.assistant import answer_assistant_question
from sevasetu.i18n import get_current_lang, translate_comparison, translate_validation_result
from sevasetu.models import Application, CorrectionSuggestion, Service, ServiceCategory, db
from sevasetu.services import (
    apply_correction_decision,
    create_application,
    handle_document_upload,
    run_validation,
    save_application_values,
)

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _check_owner(app_id: int):
    app_obj = db.session.get(Application, app_id)
    if not app_obj:
        return None, (jsonify({"error": "Application not found"}), 404)
    if app_obj.user_id != current_user.id and not current_user.is_admin:
        return None, (jsonify({"error": "Forbidden"}), 403)
    return app_obj, None


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "SevaSetu AI", "version": "1.0.0"})


@api_bp.route("/categories", methods=["GET"])
def list_categories():
    cats = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.display_order).all()
    return jsonify([
        {"id": c.id, "slug": c.slug, "name": c.name, "description": c.description, "icon": c.icon}
        for c in cats
    ])


@api_bp.route("/services", methods=["GET"])
def list_services():
    svcs = Service.query.filter_by(is_active=True).order_by(Service.name).all()
    return jsonify([
        {
            "id": s.id,
            "slug": s.slug,
            "name": s.name,
            "category": s.category.slug,
            "short_description": s.short_description,
            "current_version": s.current_version,
            "fields_count": len(s.fields),
            "required_documents": [d.display_name for d in s.doc_requirements if d.is_mandatory],
        }
        for s in svcs
    ])


@api_bp.route("/services/<int:service_id>/form", methods=["GET"])
def service_form_config(service_id):
    svc = db.session.get(Service, service_id)
    if not svc:
        return jsonify({"error": "Service not found"}), 404
    return jsonify({
        "id": svc.id,
        "name": svc.name,
        "version": svc.current_version,
        "fields": [
            {
                "field_key": f.field_key,
                "canonical_key": f.canonical_key,
                "label": f.label,
                "type": f.field_type,
                "section": f.section,
                "required": f.is_required,
                "sensitive": f.is_sensitive,
                "options": f.options_json,
            }
            for f in svc.fields
        ],
        "documents": [
            {
                "doc_type": d.doc_type,
                "display_name": d.display_name,
                "mandatory": d.is_mandatory,
                "allowed_formats": d.allowed_formats,
            }
            for d in svc.doc_requirements
        ],
    })


@api_bp.route("/applications", methods=["GET", "POST"])
@login_required
def applications_collection():
    if request.method == "GET":
        apps = Application.query.filter_by(user_id=current_user.id).order_by(Application.updated_at.desc()).all()
        return jsonify([
            {
                "id": a.id,
                "reference_number": a.reference_number,
                "service": a.service.name,
                "status": a.status,
                "readiness_score": a.readiness_score,
                "readiness_category": a.readiness_category,
                "rule_version": a.rule_version_number,
            }
            for a in apps
        ])

    data = request.get_json(silent=True) or {}
    svc = db.session.get(Service, data.get("service_id")) if data.get("service_id") else None
    if not svc:
        return jsonify({"error": "Valid service_id is required"}), 400
    app_obj = create_application(current_user, svc, data.get("values") or {})
    return jsonify({
        "id": app_obj.id,
        "reference_number": app_obj.reference_number,
        "status": app_obj.status,
        "rule_version": app_obj.rule_version_number,
    }), 201


@api_bp.route("/applications/<int:app_id>", methods=["GET", "PATCH"])
@login_required
def application_item(app_id):
    app_obj, err = _check_owner(app_id)
    if err:
        return err
    if request.method == "PATCH":
        data = request.get_json(silent=True) or {}
        save_application_values(app_obj, data.get("values") or {})
        db.session.commit()
    latest = app_obj.sessions[0] if app_obj.sessions else None
    return jsonify({
        "id": app_obj.id,
        "reference_number": app_obj.reference_number,
        "service": app_obj.service.name,
        "status": app_obj.status,
        "readiness_score": app_obj.readiness_score,
        "readiness_category": app_obj.readiness_category,
        "latest_summary": latest.summary_json if latest else None,
        "score_breakdown": latest.score_breakdown_json if latest else None,
    })


@api_bp.route("/applications/<int:app_id>/documents", methods=["POST"])
@login_required
def upload_doc_api(app_id):
    app_obj, err = _check_owner(app_id)
    if err:
        return err
    doc_type = request.form.get("doc_type") or "supporting_doc"
    doc, upload_err = handle_document_upload(app_obj, current_user, request.files.get("document"), doc_type)
    if upload_err:
        return jsonify({"error": upload_err}), 400
    return jsonify({
        "id": doc.id,
        "doc_type": doc.doc_type,
        "filename": doc.original_filename,
        "quality_status": doc.quality_status,
        "quality_score": doc.quality_score,
        "quality_issues": doc.quality_issues_json,
        "ocr_engine": doc.ocr_engine,
        "ocr_confidence": doc.ocr_confidence,
        "extracted_fields": [
            {
                "original_label": e.original_label,
                "canonical_key": e.canonical_key,
                "value": e.extracted_value,
                "confidence": e.confidence,
                "mapping_status": e.mapping_status,
            }
            for e in doc.extracted_items
        ],
    }), 201


@api_bp.route("/applications/<int:app_id>/validate", methods=["POST"])
@login_required
def validate_api(app_id):
    app_obj, err = _check_owner(app_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    active_lang = data.get("activeLanguage") or data.get("language") or request.args.get("lang") or get_current_lang()
    sess = run_validation(app_obj, user=current_user)
    return jsonify({
        "session_id": sess.id,
        "language": active_lang,
        "readiness_score": sess.readiness_score,
        "readiness_category": sess.readiness_category,
        "score_breakdown": sess.score_breakdown_json,
        "summary": sess.summary_json,
        "results": [
            {
                "severity": r.severity,
                "status": r.status,
                **translate_validation_result(r, active_lang),
            }
            for r in sess.results
        ],
        "comparisons": [
            {
                "type": c.comparison_type,
                "canonical_key": c.canonical_key,
                "source_a": {"name": translate_comparison(c, active_lang)["source_a_name"], "label": c.source_a_label, "value": c.source_a_value},
                "source_b": {"name": c.source_b_name, "label": c.source_b_label, "value": c.source_b_value},
                "result": c.result,
                "similarity_score": c.similarity_score,
                "explanation": translate_comparison(c, active_lang)["explanation"],
            }
            for c in sess.comparisons
        ],
    })


@api_bp.route("/applications/<int:app_id>/suggestions/<int:suggestion_id>", methods=["POST"])
@login_required
def decide_suggestion_api(app_id, suggestion_id):
    app_obj, err = _check_owner(app_id)
    if err:
        return err
    suggestion = CorrectionSuggestion.query.filter_by(id=suggestion_id, application_id=app_obj.id).first()
    if not suggestion:
        return jsonify({"error": "Suggestion not found"}), 404
    data = request.get_json(silent=True) or {}
    decision = data.get("decision")
    if decision not in ("accepted", "rejected", "manual_review"):
        return jsonify({"error": "decision must be accepted, rejected, or manual_review"}), 400
    sess = apply_correction_decision(app_obj, suggestion, decision, current_user, data.get("manual_value"))
    return jsonify({
        "decision": decision,
        "readiness_score": sess.readiness_score if sess else app_obj.readiness_score,
        "readiness_category": sess.readiness_category if sess else app_obj.readiness_category,
    })


@api_bp.route("/assistant", methods=["POST"])
def assistant_api():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    lang = data.get("activeLanguage") or data.get("language") or get_current_lang()
    context = {}
    app_id = data.get("application_id")
    if app_id and current_user.is_authenticated:
        app_obj = db.session.get(Application, int(app_id))
        if app_obj and (app_obj.user_id == current_user.id or current_user.is_admin):
            context["readiness_score"] = app_obj.readiness_score
    return jsonify(answer_assistant_question(question, lang=lang, context=context))
