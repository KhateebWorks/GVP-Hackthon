"""Secure Administrator Dashboard routes: services, fields, rules, versions,
semantic field aliases, translations, and audit trail."""
import re
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from sevasetu.models import (
    Application,
    AuditLog,
    DocumentRequirement,
    FieldAlias,
    Service,
    ServiceCategory,
    ServiceField,
    ServiceVersion,
    Translation,
    User,
    ValidationRule,
    db,
)
from sevasetu.services import log_audit

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


@admin_bp.route("/")
@admin_required
def index():
    services = Service.query.order_by(Service.category_id, Service.name).all()
    categories = ServiceCategory.query.order_by(ServiceCategory.display_order).all()
    stats = {
        "services": len(services),
        "categories": len(categories),
        "users": User.query.count(),
        "applications": Application.query.count(),
        "aliases": FieldAlias.query.filter_by(is_active=True).count(),
        "audit_events": AuditLog.query.count(),
    }
    return render_template("admin/index.html", services=services, categories=categories, stats=stats)


@admin_bp.route("/services/new", methods=["GET", "POST"])
@admin_required
def new_service():
    categories = ServiceCategory.query.order_by(ServiceCategory.display_order).all()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        cat_id = request.form.get("category_id", type=int)
        short_desc = (request.form.get("short_description") or "").strip()
        desc = (request.form.get("description") or "").strip()
        elig = (request.form.get("eligibility_summary") or "").strip()
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        if not name or not cat_id or not short_desc:
            flash("Name, category, and short description are required.", "danger")
            return render_template("admin/service_form.html", categories=categories, service=None)
        if Service.query.filter_by(slug=slug).first():
            slug = f"{slug}-{Service.query.count() + 1}"
        svc = Service(
            category_id=cat_id, slug=slug, name=name, short_description=short_desc,
            description=desc, eligibility_summary=elig, current_version=1, is_active=True,
        )
        db.session.add(svc)
        db.session.flush()
        db.session.add(ServiceVersion(
            service_id=svc.id, version_number=1,
            change_summary="Initial version created via Admin Dashboard",
            published_by=current_user.id, is_published=True,
        ))
        log_audit("admin_service_created", f"Created service '{name}'.", user=current_user)
        db.session.commit()
        flash(f"Service '{name}' created.", "success")
        return redirect(url_for("admin.configure_service", service_id=svc.id))
    return render_template("admin/service_form.html", categories=categories, service=None)


@admin_bp.route("/services/<int:service_id>/config", methods=["GET"])
@admin_required
def configure_service(service_id):
    service = db.session.get(Service, service_id) or abort(404)
    return render_template("admin/service_config.html", service=service)


@admin_bp.route("/services/<int:service_id>/toggle", methods=["POST"])
@admin_required
def toggle_service(service_id):
    service = db.session.get(Service, service_id) or abort(404)
    service.is_active = not service.is_active
    log_audit("admin_service_toggled", f"Service '{service.name}' active={service.is_active}.", user=current_user)
    db.session.commit()
    flash(f"Service '{service.name}' is now {'active' if service.is_active else 'inactive'}.", "info")
    return redirect(url_for("admin.index"))


@admin_bp.route("/services/<int:service_id>/fields/add", methods=["POST"])
@admin_required
def add_field(service_id):
    service = db.session.get(Service, service_id) or abort(404)
    fk = re.sub(r"[^a-z0-9_]+", "_", (request.form.get("field_key") or "").lower()).strip("_")
    label = (request.form.get("label") or "").strip()
    ck = (request.form.get("canonical_key") or "").strip() or None
    ftype = request.form.get("field_type") or "text"
    section = (request.form.get("section") or "General").strip()
    is_req = request.form.get("is_required") == "1"
    if not fk or not label:
        flash("Field key and label are required.", "danger")
        return redirect(url_for("admin.configure_service", service_id=service.id))
    if ServiceField.query.filter_by(service_id=service.id, field_key=fk).first():
        flash(f"Field key '{fk}' already exists.", "warning")
        return redirect(url_for("admin.configure_service", service_id=service.id))
    db.session.add(ServiceField(
        service_id=service.id, field_key=fk, canonical_key=ck, label=label,
        field_type=ftype, section=section, is_required=is_req,
        display_order=len(service.fields) + 1,
    ))
    log_audit("admin_field_added", f"Added field '{fk}' to service '{service.name}'.", user=current_user)
    db.session.commit()
    flash(f"Field '{label}' added.", "success")
    return redirect(url_for("admin.configure_service", service_id=service.id))


@admin_bp.route("/services/<int:service_id>/rules/add", methods=["POST"])
@admin_required
def add_rule(service_id):
    service = db.session.get(Service, service_id) or abort(404)
    fk = (request.form.get("field_key") or "").strip()
    rtype = (request.form.get("rule_type") or "").strip()
    severity = (request.form.get("severity") or "high").strip()
    msg = (request.form.get("error_message") or "").strip()
    expl = (request.form.get("explanation") or "").strip()
    if not fk or not rtype or not msg:
        flash("Field key, rule type, and error message are required.", "danger")
        return redirect(url_for("admin.configure_service", service_id=service.id))
    db.session.add(ValidationRule(
        service_id=service.id, field_key=fk, rule_type=rtype,
        severity=severity, error_message=msg, explanation=expl,
    ))
    log_audit("admin_rule_added", f"Added rule '{rtype}' on '{fk}' for '{service.name}'.", user=current_user)
    db.session.commit()
    flash("Validation rule added.", "success")
    return redirect(url_for("admin.configure_service", service_id=service.id))


@admin_bp.route("/services/<int:service_id>/docs/add", methods=["POST"])
@admin_required
def add_doc_req(service_id):
    service = db.session.get(Service, service_id) or abort(404)
    dtype = re.sub(r"[^a-z0-9_]+", "_", (request.form.get("doc_type") or "").lower()).strip("_")
    dname = (request.form.get("display_name") or "").strip()
    mand = request.form.get("is_mandatory") == "1"
    if not dtype or not dname:
        flash("Document type and display name are required.", "danger")
        return redirect(url_for("admin.configure_service", service_id=service.id))
    db.session.add(DocumentRequirement(
        service_id=service.id, doc_type=dtype, display_name=dname,
        is_mandatory=mand, display_order=len(service.doc_requirements) + 1,
    ))
    log_audit("admin_doc_req_added", f"Added document requirement '{dname}' to '{service.name}'.", user=current_user)
    db.session.commit()
    flash(f"Document requirement '{dname}' added.", "success")
    return redirect(url_for("admin.configure_service", service_id=service.id))


@admin_bp.route("/services/<int:service_id>/publish", methods=["POST"])
@admin_required
def publish_version(service_id):
    service = db.session.get(Service, service_id) or abort(404)
    summary = (request.form.get("change_summary") or "Configuration update").strip()
    new_ver = service.current_version + 1
    service.current_version = new_ver
    db.session.add(ServiceVersion(
        service_id=service.id,
        version_number=new_ver,
        change_summary=summary,
        published_by=current_user.id,
        is_published=True,
        config_snapshot={
            "fields_count": len(service.fields),
            "rules_count": len(service.rules),
            "docs_count": len(service.doc_requirements),
        },
    ))
    log_audit(
        "admin_version_published",
        f"Published v{new_ver} for '{service.name}': {summary}",
        user=current_user,
        rule_version=new_ver,
    )
    db.session.commit()
    flash(f"Published rule version v{new_ver} for {service.name}. Existing applications retain their prior version.", "success")
    return redirect(url_for("admin.configure_service", service_id=service.id))


@admin_bp.route("/aliases", methods=["GET", "POST"])
@admin_required
def aliases():
    if request.method == "POST":
        ck = (request.form.get("canonical_key") or "").strip().lower()
        alias_lbl = (request.form.get("alias_label") or "").strip()
        conf = request.form.get("confidence") or "confirmed"
        notes = (request.form.get("notes") or "").strip()
        if ck and alias_lbl:
            max_v = db.session.query(db.func.max(FieldAlias.alias_version)).scalar() or 1
            db.session.add(FieldAlias(
                canonical_key=ck, alias_label=alias_lbl, confidence=conf,
                alias_version=max_v + 1, notes=notes,
            ))
            log_audit("admin_alias_added", f"Added semantic alias '{alias_lbl}' -> '{ck}' ({conf}).", user=current_user)
            db.session.commit()
            flash(f"Alias '{alias_lbl}' → '{ck}' added (v{max_v + 1}).", "success")
        return redirect(url_for("admin.aliases"))
    all_aliases = FieldAlias.query.order_by(FieldAlias.canonical_key, FieldAlias.alias_label).all()
    return render_template("admin/aliases.html", aliases=all_aliases)


@admin_bp.route("/translations", methods=["GET", "POST"])
@admin_required
def translations():
    if request.method == "POST":
        lang = request.form.get("lang_code") or "en"
        key = (request.form.get("t_key") or "").strip()
        val = (request.form.get("t_value") or "").strip()
        if lang in ("en", "te", "hi") and key and val:
            row = Translation.query.filter_by(lang_code=lang, t_key=key).first()
            if row:
                row.t_value = val
            else:
                db.session.add(Translation(lang_code=lang, t_key=key, t_value=val))
            db.session.commit()
            flash("Translation saved.", "success")
        return redirect(url_for("admin.translations"))
    lang_filter = request.args.get("lang") or "en"
    rows = Translation.query.filter_by(lang_code=lang_filter).order_by(Translation.t_key).all()
    return render_template("admin/translations.html", rows=rows, lang_filter=lang_filter)


@admin_bp.route("/audit-logs")
@admin_required
def audit_logs():
    page = request.args.get("page", 1, type=int)
    event_filter = (request.args.get("event") or "").strip()
    query = AuditLog.query
    if event_filter:
        query = query.filter_by(event_type=event_filter)
    pagination = query.order_by(AuditLog.created_at.desc()).paginate(page=page, per_page=25, error_out=False)
    event_types = [r[0] for r in db.session.query(AuditLog.event_type).distinct().order_by(AuditLog.event_type).all()]
    return render_template("admin/audit_logs.html", pagination=pagination, event_types=event_types, event_filter=event_filter)
