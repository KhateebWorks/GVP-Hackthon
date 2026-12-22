"""Government Officer REST APIs.

Officers can ONLY access applications assigned to them (admins may inspect all).
AI NEVER approves or rejects an application; only an officer can make official decisions.
"""
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request, session
from sevasetu import db
from sevasetu.audit import log_audit, notify_user
from sevasetu.models import Application, ValidationRun
from sevasetu.routes.applicant_api import _serialize_full_application
from sevasetu.security import get_current_user, role_required, safe_strip

officer_api_bp = Blueprint("officer_api", __name__)


@officer_api_bp.route("/api/officer/dashboard", methods=["GET"])
@role_required("officer", "admin")
def api_officer_dashboard():
    user = get_current_user()
    lang = session.get("lang", "en")
    q = Application.query
    if user.role == "officer":
        q = q.filter_by(assigned_officer_id=user.id)
    apps = q.order_by(Application.updated_at.desc()).all()

    counts = {
        "assigned": len(apps),
        "pending_review": sum(1 for a in apps if a.status in ("submitted", "under_review")),
        "info_requested": sum(1 for a in apps if a.status == "info_requested"),
        "approved": sum(1 for a in apps if a.status == "approved"),
        "rejected": sum(1 for a in apps if a.status == "rejected"),
    }
    return jsonify({
        "user": user.to_dict(),
        "counts": counts,
        "applications": [a.to_summary(lang) for a in apps],
    })


@officer_api_bp.route("/api/officer/applications/<int:app_id>", methods=["GET"])
@role_required("officer", "admin")
def api_officer_get_app(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if user.role == "officer" and app_obj.assigned_officer_id != user.id:
        return jsonify({"error": "Forbidden: application is not assigned to you."}), 403
    return jsonify({"application": _serialize_full_application(app_obj)})


@officer_api_bp.route("/api/officer/applications/<int:app_id>/decision", methods=["POST"])
@role_required("officer", "admin")
def api_officer_decision(app_id):
    user = get_current_user()
    app_obj = Application.query.get_or_404(app_id)
    if user.role == "officer" and app_obj.assigned_officer_id != user.id:
        return jsonify({"error": "Forbidden: application is not assigned to you."}), 403

    data = request.get_json(silent=True) or {}
    new_status = safe_strip(data.get("status"), 30)
    remarks = safe_strip(data.get("remarks"), 1000)
    allowed = ("under_review", "info_requested", "approved", "rejected")
    if new_status not in allowed:
        return jsonify({"error": f"Invalid status. Allowed: {', '.join(allowed)}"}), 400
    if new_status in ("info_requested", "rejected") and len(remarks) < 5:
        return jsonify({"error": "Please provide clear officer remarks when requesting info or rejecting."}), 400

    old_status = app_obj.status
    app_obj.status = new_status
    if remarks:
        app_obj.officer_remarks = remarks
    if new_status in ("approved", "rejected"):
        app_obj.decided_at = datetime.now(timezone.utc).replace(tzinfo=None)

    log_audit(
        f"officer_status_{new_status}",
        user=user,
        application=app_obj,
        entity_type="application",
        entity_id=app_obj.id,
        original_value=old_status,
        new_value=new_status,
        details={"remarks": remarks, "authority_role": user.role},
    )
    notify_user(
        app_obj.applicant_id,
        f"Application Status Updated: {new_status.replace('_', ' ').title()}",
        f"Officer {user.full_name} updated {app_obj.reference_no} to '{new_status.replace('_', ' ').title()}'. Remarks: {remarks or 'None'}",
        title_hi=f"आवेदन स्थिति अद्यतन: {new_status.replace('_', ' ').title()}",
        message_hi=f"अधिकारी {user.full_name} ने {app_obj.reference_no} की स्थिति बदली। टिप्पणी: {remarks or 'कोई नहीं'}",
        title_te=f"దరఖాస్తు స్థితి నవీకరించబడింది: {new_status.replace('_', ' ').title()}",
        message_te=f"అధికారి {user.full_name} {app_obj.reference_no} స్థితిని మార్చారు. వ్యాఖ్యలు: {remarks or 'లేవు'}",
        application_id=app_obj.id,
        level="success" if new_status == "approved" else ("warning" if new_status in ("info_requested", "rejected") else "info"),
    )
    db.session.commit()
    return jsonify({"application": _serialize_full_application(app_obj)})
