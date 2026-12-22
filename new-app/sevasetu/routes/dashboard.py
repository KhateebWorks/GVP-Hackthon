"""User Dashboard & Guided Pre-Submission Validation Workflow routes."""
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from sevasetu.engine.scorer import diff_validation_sessions
from sevasetu.models import (
    Application,
    ApplicationReport,
    AuditLog,
    CorrectionSuggestion,
    Service,
    ServiceCategory,
    UploadedDocument,
    ValidationSession,
    db,
)
from sevasetu.services import (
    apply_correction_decision,
    create_application,
    create_pdf_report,
    delete_uploaded_document,
    handle_document_upload,
    log_audit,
    run_validation,
    save_application_values,
)

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


def _get_owned_app(app_id: int) -> Application:
    app_obj = db.session.get(Application, app_id)
    if not app_obj:
        abort(404)
    if app_obj.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return app_obj


@dashboard_bp.route("/")
@login_required
def index():
    apps = Application.query.filter_by(user_id=current_user.id).order_by(Application.updated_at.desc()).all()
    stats = {
        "total": len(apps),
        "drafts": sum(1 for a in apps if a.status == "draft"),
        "validated": sum(1 for a in apps if a.status in ("validated", "ready")),
        "attention": sum(1 for a in apps if a.status == "needs_attention"),
    }
    recent_logs = (
        AuditLog.query.filter_by(user_id=current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(8)
        .all()
    )
    return render_template("dashboard/index.html", apps=apps, stats=stats, recent_logs=recent_logs)


@dashboard_bp.route("/new", methods=["GET", "POST"])
@login_required
def new_application():
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.display_order).all()
    services = Service.query.filter_by(is_active=True).order_by(Service.name).all()
    selected_slug = request.args.get("service") or ""
    selected_service = Service.query.filter_by(slug=selected_slug, is_active=True).first() if selected_slug else None

    if request.method == "POST":
        svc_id = request.form.get("service_id", type=int)
        svc = db.session.get(Service, svc_id) if svc_id else None
        if not svc or not svc.is_active:
            flash("Please select a valid service.", "danger")
            return redirect(url_for("dashboard.new_application"))
        initial_vals = {f.field_key: request.form.get(f"field_{f.field_key}", "") for f in svc.fields}
        app_obj = create_application(current_user, svc, initial_vals)
        if request.form.get("action") == "save_and_validate":
            run_validation(app_obj, user=current_user)
            flash(f"Application {app_obj.reference_number} created and validated.", "success")
        else:
            flash(f"Draft application {app_obj.reference_number} saved.", "success")
        return redirect(url_for("dashboard.application_detail", app_id=app_obj.id))

    return render_template(
        "dashboard/new_application.html",
        categories=categories,
        services=services,
        selected_service=selected_service,
    )


@dashboard_bp.route("/applications/<int:app_id>")
@login_required
def application_detail(app_id):
    app_obj = _get_owned_app(app_id)
    values = app_obj.values_dict()
    latest_session = app_obj.sessions[0] if app_obj.sessions else None
    uploaded_types = {d.doc_type for d in app_obj.documents}
    pending_suggestions = (
        CorrectionSuggestion.query.filter_by(application_id=app_obj.id, decision="pending")
        .order_by(CorrectionSuggestion.id.desc())
        .all()
    )
    # Deduplicate pending suggestions by field_key + suggested_value
    seen_s = set()
    unique_suggestions = []
    for s in pending_suggestions:
        sig = (s.field_key, (s.suggested_value or "").strip())
        if sig not in seen_s:
            seen_s.add(sig)
            unique_suggestions.append(s)

    # Group fields by section for clean UI
    sections = {}
    for f in app_obj.service.fields:
        sections.setdefault(f.section, []).append(f)

    # Check if banking section exists
    has_banking = any(f.field_key in ("account_number", "ifsc_code", "account_holder_name") for f in app_obj.service.fields)
    banking_status = {}
    if has_banking and latest_session:
        acc_res = [r for r in latest_session.results if r.field_key in ("account_number", "ifsc_code")]
        cmp_bank = [c for c in latest_session.comparisons if c.comparison_type == "banking"]
        banking_status = {
            "format_valid": all(r.status == "valid" for r in acc_res) if acc_res else False,
            "doc_match": any(c.result == "match" for c in cmp_bank),
            "mismatch": any(c.result == "mismatch" for c in cmp_bank),
            "manual_review": any(c.result == "review" for c in cmp_bank),
            "external_unavailable": True,
        }

    return render_template(
        "dashboard/application_detail.html",
        app_obj=app_obj,
        values=values,
        sections=sections,
        latest_session=latest_session,
        uploaded_types=uploaded_types,
        suggestions=unique_suggestions,
        banking_status=banking_status,
        has_banking=has_banking,
    )


@dashboard_bp.route("/applications/<int:app_id>/save", methods=["POST"])
@login_required
def save_fields(app_id):
    app_obj = _get_owned_app(app_id)
    new_vals = {f.field_key: request.form.get(f"field_{f.field_key}", "") for f in app_obj.service.fields}
    save_application_values(app_obj, new_vals)
    log_audit("application_updated", "Applicant saved updated form details.", user=current_user, application=app_obj)
    db.session.commit()
    if request.form.get("revalidate") == "1":
        run_validation(app_obj, user=current_user)
        flash("Details saved and application revalidated.", "success")
    else:
        flash("Application draft saved.", "success")
    return redirect(url_for("dashboard.application_detail", app_id=app_id))


@dashboard_bp.route("/applications/<int:app_id>/upload", methods=["POST"])
@login_required
def upload_document(app_id):
    app_obj = _get_owned_app(app_id)
    doc_type = (request.form.get("doc_type") or "supporting_doc").strip()
    file_obj = request.files.get("document")
    doc, err = handle_document_upload(app_obj, current_user, file_obj, doc_type)
    if err:
        flash(err, "danger")
    else:
        if doc.quality_status == "poor":
            flash(f"Uploaded '{doc.original_filename}', but quality is POOR: {' '.join(doc.quality_issues_json or [])}", "warning")
        elif doc.quality_status == "warning":
            flash(f"Uploaded '{doc.original_filename}' with quality notice: {' '.join(doc.quality_issues_json or [])}", "warning")
        elif doc.quality_status == "corrupt":
            flash(f"File '{doc.original_filename}' could not be read: {' '.join(doc.quality_issues_json or [])}", "danger")
        else:
            flash(f"Uploaded '{doc.original_filename}' — extracted {len(doc.extracted_items)} field(s).", "success")
        run_validation(app_obj, user=current_user)
    return redirect(url_for("dashboard.application_detail", app_id=app_id) + "#documents")


@dashboard_bp.route("/applications/<int:app_id>/documents/<int:doc_id>/delete", methods=["POST"])
@login_required
def delete_document(app_id, doc_id):
    app_obj = _get_owned_app(app_id)
    doc = UploadedDocument.query.filter_by(id=doc_id, application_id=app_obj.id).first_or_404()
    delete_uploaded_document(app_obj, doc, current_user)
    run_validation(app_obj, user=current_user)
    flash("Document deleted and application revalidated.", "info")
    return redirect(url_for("dashboard.application_detail", app_id=app_id) + "#documents")


@dashboard_bp.route("/applications/<int:app_id>/validate", methods=["POST"])
@login_required
def validate_now(app_id):
    app_obj = _get_owned_app(app_id)
    sess = run_validation(app_obj, user=current_user)
    flash(f"Validation complete — Readiness Score: {sess.readiness_score}/100 ({sess.readiness_category}).", "success")
    return redirect(url_for("dashboard.application_detail", app_id=app_id) + "#results")


@dashboard_bp.route("/applications/<int:app_id>/suggestions/<int:suggestion_id>/decide", methods=["POST"])
@login_required
def decide_suggestion(app_id, suggestion_id):
    app_obj = _get_owned_app(app_id)
    suggestion = CorrectionSuggestion.query.filter_by(id=suggestion_id, application_id=app_obj.id).first_or_404()
    decision = request.form.get("decision") or ""
    manual_val = request.form.get("manual_value")
    if decision not in ("accepted", "rejected", "manual_review"):
        flash("Invalid correction action.", "danger")
        return redirect(url_for("dashboard.application_detail", app_id=app_id))
    apply_correction_decision(app_obj, suggestion, decision, current_user, manual_val)
    msg_map = {
        "accepted": "Suggested value applied to your draft and application revalidated.",
        "rejected": "Existing value preserved and your decision has been recorded.",
        "manual_review": "Manual edit saved to your draft and application revalidated.",
    }
    flash(msg_map[decision], "success")
    return redirect(url_for("dashboard.application_detail", app_id=app_id) + "#suggestions")


@dashboard_bp.route("/applications/<int:app_id>/report")
@login_required
def view_report(app_id):
    app_obj = _get_owned_app(app_id)
    latest_session = app_obj.sessions[0] if app_obj.sessions else run_validation(app_obj, user=current_user)
    return render_template("dashboard/report.html", app_obj=app_obj, session_obj=latest_session)


@dashboard_bp.route("/applications/<int:app_id>/report/pdf")
@login_required
def download_pdf(app_id):
    app_obj = _get_owned_app(app_id)
    report = create_pdf_report(app_obj, current_user)
    return send_file(report.file_path, as_attachment=True, download_name=f"{report.report_number}.pdf")


@dashboard_bp.route("/applications/<int:app_id>/compare")
@login_required
def compare_reports(app_id):
    app_obj = _get_owned_app(app_id)
    sessions = app_obj.sessions
    if len(sessions) < 2:
        flash("Run at least two validations to compare report changes.", "info")
        return redirect(url_for("dashboard.application_detail", app_id=app_id))
    new_id = request.args.get("new", type=int) or sessions[0].id
    old_id = request.args.get("old", type=int) or sessions[1].id
    new_s = ValidationSession.query.filter_by(id=new_id, application_id=app_obj.id).first_or_404()
    old_s = ValidationSession.query.filter_by(id=old_id, application_id=app_obj.id).first_or_404()
    diff = diff_validation_sessions(old_s, new_s)
    return render_template("dashboard/compare_reports.html", app_obj=app_obj, sessions=sessions, old_s=old_s, new_s=new_s, diff=diff)


@dashboard_bp.route("/applications/<int:app_id>/delete", methods=["POST"])
@login_required
def delete_application(app_id):
    app_obj = _get_owned_app(app_id)
    ref = app_obj.reference_number
    log_audit("application_deleted", f"Deleted application draft {ref}.", user=current_user)
    db.session.delete(app_obj)
    db.session.commit()
    flash(f"Application {ref} deleted.", "info")
    return redirect(url_for("dashboard.index"))
