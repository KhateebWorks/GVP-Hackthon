"""Administrator REST APIs: live analytics, rule config & simulator, services/docs,
users/departments/officers, banking/payment monitors, audit logs, PDF/CSV exports.
"""
import json
from io import BytesIO
from types import SimpleNamespace

from flask import Blueprint, jsonify, request, send_file

from sevasetu import db
from sevasetu.audit import log_audit
from sevasetu.models import (
    Application,
    AuditLog,
    BankingRecord,
    BankVerificationLog,
    Department,
    PaymentTransaction,
    Service,
    User,
    ValidationIssue,
    ValidationRule,
    ValidationRun,
)
from sevasetu.reports.exporter import generate_analytics_csv, generate_analytics_pdf
from sevasetu.security import get_current_user, hash_password, role_required, safe_strip
from sevasetu.validation.engine import evaluate_payload_against_rules

admin_api_bp = Blueprint("admin_api", __name__)


def _compute_live_analytics():
    apps = Application.query.all()
    issues = ValidationIssue.query.all()
    banks = BankingRecord.query.all()
    payments = PaymentTransaction.query.all()
    svcs = Service.query.all()

    summary = {
        "total_applications": len(apps),
        "under_review": sum(1 for a in apps if a.status in ("submitted", "under_review")),
        "needs_correction": sum(1 for a in apps if a.status in ("needs_correction", "info_requested")),
        "validated_ready": sum(1 for a in apps if a.status == "validated_ready"),
        "approved": sum(1 for a in apps if a.status == "approved"),
        "rejected": sum(1 for a in apps if a.status == "rejected"),
        "with_validation_errors": sum(1 for a in apps if (a.latest_issue_count or 0) > 0),
        "total_validation_runs": ValidationRun.query.count(),
        "banking_records": len(banks),
        "banking_simulated_count": sum(1 for b in banks if b.is_simulated_mode),
        "banking_verified_provider": sum(1 for b in banks if b.verification_status == "Verified by Authorised Provider"),
        "payments_total": len(payments),
        "payments_paid_inr": round(sum(p.amount_inr for p in payments if p.status == "paid"), 2),
        "missing_field_errors": sum(1 for i in issues if i.category == "missing"),
        "format_errors": sum(1 for i in issues if i.category == "format"),
        "inconsistencies": sum(1 for i in issues if i.category == "inconsistency"),
        "document_errors": sum(1 for i in issues if i.category == "document"),
        "data_entry_errors": sum(1 for i in issues if i.category in ("data_entry", "anomaly")),
    }

    service_breakdown = []
    for s in svcs:
        s_apps = [a for a in apps if a.service_id == s.id]
        service_breakdown.append({
            "service_id": s.id,
            "service_name": s.name_en,
            "count": len(s_apps),
            "avg_readiness": round(sum(a.readiness_score or 0 for a in s_apps) / len(s_apps), 1) if s_apps else 0.0,
            "open_issues": sum(a.latest_issue_count or 0 for a in s_apps),
        })

    dept_breakdown = []
    for d in Department.query.all():
        d_svcs = {s.id for s in svcs if s.department_id == d.id}
        d_apps = [a for a in apps if a.service_id in d_svcs]
        dept_breakdown.append({
            "department_name": d.name,
            "applications": len(d_apps),
            "pending": sum(1 for a in d_apps if a.status in ("submitted", "under_review", "info_requested")),
            "decided": sum(1 for a in d_apps if a.status in ("approved", "rejected")),
        })

    cat_dist = {}
    for i in issues:
        cat_dist[i.category] = cat_dist.get(i.category, 0) + 1

    return summary, service_breakdown, dept_breakdown, cat_dist


@admin_api_bp.route("/api/admin/overview", methods=["GET"])
@role_required("admin")
def api_admin_overview():
    summary, service_breakdown, dept_breakdown, cat_dist = _compute_live_analytics()
    flagged = Application.query.filter(Application.latest_issue_count > 0).order_by(Application.updated_at.desc()).limit(25).all()
    banks = BankingRecord.query.order_by(BankingRecord.updated_at.desc()).limit(25).all()
    bank_logs = BankVerificationLog.query.order_by(BankVerificationLog.created_at.desc()).limit(25).all()
    payments = PaymentTransaction.query.order_by(PaymentTransaction.created_at.desc()).limit(30).all()
    users = User.query.order_by(User.id.asc()).all()
    depts = Department.query.order_by(Department.id.asc()).all()
    services = Service.query.order_by(Service.id.asc()).all()
    rules = ValidationRule.query.order_by(ValidationRule.id.asc()).all()
    audits = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(100).all()

    return jsonify({
        "summary": summary,
        "service_breakdown": service_breakdown,
        "department_breakdown": dept_breakdown,
        "error_categories": cat_dist,
        "flagged_applications": [a.to_summary("en") for a in flagged],
        "banking_records": [b.to_dict() for b in banks],
        "banking_logs": [bl.to_dict() for bl in bank_logs],
        "payments": [p.to_dict() for p in payments],
        "users": [u.to_dict() for u in users],
        "departments": [d.to_dict() for d in depts],
        "services": [s.to_dict("en") for s in services],
        "rules": [r.to_dict() for r in rules],
        "audit_logs": [a.to_dict() for a in audits],
    })


@admin_api_bp.route("/api/admin/rules", methods=["POST"])
@role_required("admin")
def api_create_rule():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    rule_code = safe_strip(data.get("rule_code"), 80).upper().replace(" ", "_")
    if not rule_code:
        return jsonify({"error": "rule_code is required."}), 400
    if ValidationRule.query.filter_by(rule_code=rule_code).first():
        return jsonify({"error": f"Rule code '{rule_code}' already exists."}), 409

    params = data.get("params") if isinstance(data.get("params"), dict) else {}
    rule = ValidationRule(
        service_id=data.get("service_id") or None,
        rule_code=rule_code,
        category=safe_strip(data.get("category") or "format", 40),
        field_name=safe_strip(data.get("field_name") or "full_name", 80),
        rule_type=safe_strip(data.get("rule_type") or "regex", 40),
        params_json=json.dumps(params),
        severity=safe_strip(data.get("severity") or "warning", 20),
        message_en=safe_strip(data.get("message_en") or "Custom validation rule triggered.", 500),
        message_hi=safe_strip(data.get("message_hi"), 500) or None,
        message_te=safe_strip(data.get("message_te"), 500) or None,
        suggestion_en=safe_strip(data.get("suggestion_en"), 500) or "",
        is_active=bool(data.get("is_active", True)),
        is_demo_rule=True,
        created_by=user.id,
    )
    db.session.add(rule)
    db.session.flush()
    log_audit("admin_rule_created", user=user, entity_type="validation_rule", entity_id=rule.id, new_value=rule.to_dict())
    db.session.commit()
    return jsonify({"rule": rule.to_dict()}), 201


@admin_api_bp.route("/api/admin/rules/<int:rule_id>", methods=["PUT"])
@role_required("admin")
def api_update_rule(rule_id):
    user = get_current_user()
    rule = ValidationRule.query.get_or_404(rule_id)
    old = rule.to_dict()
    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        rule.is_active = bool(data["is_active"])
    if "severity" in data and data["severity"] in ("info", "warning", "error", "critical"):
        rule.severity = data["severity"]
    if "message_en" in data:
        rule.message_en = safe_strip(data["message_en"], 500)
    if "suggestion_en" in data:
        rule.suggestion_en = safe_strip(data["suggestion_en"], 500)
    if "params" in data and isinstance(data["params"], dict):
        rule.params_json = json.dumps(data["params"])
    log_audit("admin_rule_updated", user=user, entity_type="validation_rule", entity_id=rule.id,
              original_value=old, new_value=rule.to_dict())
    db.session.commit()
    return jsonify({"rule": rule.to_dict()})


@admin_api_bp.route("/api/admin/rules/simulate", methods=["POST"])
@role_required("admin")
def api_simulate_rule():
    """Dry-run a candidate validation rule against a sample payload without saving or activating it."""
    data = request.get_json(silent=True) or {}
    svc_id = data.get("service_id")
    svc = db.session.get(Service, svc_id) if svc_id else Service.query.first()
    if not svc:
        return jsonify({"error": "No service found for simulation."}), 400

    sample_form = data.get("sample_form") if isinstance(data.get("sample_form"), dict) else {}
    cand = data.get("candidate_rule") if isinstance(data.get("candidate_rule"), dict) else None
    extra = []
    if cand and cand.get("field_name") and cand.get("rule_type"):
        # Build lightweight in-memory rule object matching ValidationRule interface
        p = cand.get("params") if isinstance(cand.get("params"), dict) else {}
        extra.append(SimpleNamespace(
            rule_code=safe_strip(cand.get("rule_code") or "SIM_RULE", 80),
            category=safe_strip(cand.get("category") or "format", 40),
            field_name=safe_strip(cand.get("field_name"), 80),
            rule_type=safe_strip(cand.get("rule_type"), 40),
            severity=safe_strip(cand.get("severity") or "warning", 20),
            message_en=safe_strip(cand.get("message_en") or "Simulated rule triggered.", 500),
            message_hi=safe_strip(cand.get("message_en") or "Simulated rule triggered.", 500),
            message_te=safe_strip(cand.get("message_en") or "Simulated rule triggered.", 500),
            suggestion_en=safe_strip(cand.get("suggestion_en") or "Review field value.", 500),
            suggestion_hi=safe_strip(cand.get("suggestion_en") or "Review field value.", 500),
            suggestion_te=safe_strip(cand.get("suggestion_en") or "Review field value.", 500),
            params=lambda _p=p: _p,
        ))
    issues = evaluate_payload_against_rules(svc, sample_form, extra_rules=extra)
    sim_hits = [i for i in issues if i["rule_code"] == (extra[0].rule_code if extra else "")]
    return jsonify({
        "service": svc.name_en,
        "total_issues": len(issues),
        "candidate_rule_triggered": len(sim_hits) > 0,
        "issues": issues,
        "note": "Dry-run simulation only — no rule was saved and no application record was altered.",
    })


@admin_api_bp.route("/api/admin/services/<int:svc_id>", methods=["PUT"])
@role_required("admin")
def api_update_service(svc_id):
    user = get_current_user()
    svc = Service.query.get_or_404(svc_id)
    data = request.get_json(silent=True) or {}
    if "requires_banking" in data:
        svc.requires_banking = bool(data["requires_banking"])
    if "has_application_fee" in data:
        svc.has_application_fee = bool(data["has_application_fee"])
    if "fee_amount_inr" in data:
        svc.fee_amount_inr = max(0.0, float(data["fee_amount_inr"] or 0.0))
    if "is_active" in data:
        svc.is_active = bool(data["is_active"])
    if "required_docs" in data and isinstance(data["required_docs"], list):
        svc.required_docs_json = json.dumps(data["required_docs"], ensure_ascii=False)
    log_audit("admin_service_updated", user=user, entity_type="service", entity_id=svc.id,
              details={"fee_amount_inr": svc.fee_amount_inr, "requires_banking": svc.requires_banking})
    db.session.commit()
    return jsonify({"service": svc.to_dict("en")})


@admin_api_bp.route("/api/admin/officers", methods=["POST"])
@role_required("admin")
def api_create_officer():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    email = safe_strip(data.get("email"), 180).lower()
    name = safe_strip(data.get("full_name"), 140)
    pw = data.get("password") or "Officer@123"
    dept_id = data.get("department_id") or None
    if not email or not name:
        return jsonify({"error": "Name and email are required."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists."}), 409
    o = User(full_name=name, email=email, password_hash=hash_password(pw), role="officer", department_id=dept_id)
    db.session.add(o)
    db.session.flush()
    log_audit("admin_officer_created", user=user, entity_type="user", entity_id=o.id, details={"email": email, "dept": dept_id})
    db.session.commit()
    return jsonify({"user": o.to_dict()}), 201


@admin_api_bp.route("/api/admin/reports/export.csv", methods=["GET"])
@role_required("admin")
def api_export_csv():
    apps = Application.query.order_by(Application.created_at.desc()).all()
    rows = [{
        "reference_no": a.reference_no,
        "service": a.service.name_en if a.service else "",
        "status": a.status,
        "readiness_score": round(a.readiness_score or 0, 1),
        "initial_issues": a.initial_issue_count if a.initial_issue_count is not None else 0,
        "latest_issues": a.latest_issue_count or 0,
        "banking_status": a.banking.verification_status if a.banking else "Not Required",
        "created_at": a.created_at.isoformat() if a.created_at else "",
    } for a in apps]
    csv_text = generate_analytics_csv(rows)
    return send_file(
        BytesIO(csv_text.encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="sevasetu_applications_report.csv",
    )


@admin_api_bp.route("/api/admin/reports/export.pdf", methods=["GET"])
@role_required("admin")
def api_export_pdf():
    summary, service_breakdown, _, _ = _compute_live_analytics()
    pdf_bytes = generate_analytics_pdf(summary, service_breakdown)
    return send_file(
        BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name="sevasetu_analytics_report.pdf",
    )
