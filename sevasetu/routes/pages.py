from flask import Blueprint, abort, redirect, render_template, session, url_for
from sevasetu.models import Application, Service
from sevasetu.security import get_current_user, login_required, role_required

pages_bp = Blueprint("pages", __name__)


@pages_bp.route("/")
def index():
    lang = session.get("lang", "en")
    services = Service.query.filter_by(is_active=True).order_by(Service.id.asc()).all()
    stats = {
        "services": len(services),
        "applications": Application.query.count(),
        "demo_app": Application.query.filter_by(reference_no="SS-2026-DEMO01").first(),
    }
    return render_template("index.html", services=[s.to_dict(lang) for s in services], stats=stats)


@pages_bp.route("/login")
def login_page():
    user = get_current_user()
    if user:
        if user.role == "admin":
            return redirect(url_for("pages.admin_dashboard"))
        if user.role == "officer":
            return redirect(url_for("pages.officer_dashboard"))
        return redirect(url_for("pages.applicant_dashboard"))
    return render_template("auth/login.html")


@pages_bp.route("/register")
def register_page():
    return render_template("auth/register.html")


@pages_bp.route("/services")
def services_page():
    lang = session.get("lang", "en")
    services = Service.query.filter_by(is_active=True).order_by(Service.id.asc()).all()
    return render_template("applicant/services.html", services=[s.to_dict(lang) for s in services])


@pages_bp.route("/dashboard")
@login_required
def applicant_dashboard():
    user = get_current_user()
    if user.role == "admin":
        return redirect(url_for("pages.admin_dashboard"))
    if user.role == "officer":
        return redirect(url_for("pages.officer_dashboard"))
    return render_template("applicant/dashboard.html")


@pages_bp.route("/applications")
@role_required("applicant", "admin")
def my_applications_page():
    return render_template("applicant/applications.html")


@pages_bp.route("/apply/<int:service_id>")
@role_required("applicant")
def apply_new_page(service_id):
    svc = Service.query.get_or_404(service_id)
    if not svc.is_active:
        abort(404)
    return render_template("applicant/apply.html", service=svc.to_dict(session.get("lang", "en")), application_id=None)


@pages_bp.route("/applications/<int:app_id>")
@login_required
def application_detail_page(app_id):
    app_obj = Application.query.get_or_404(app_id)
    user = get_current_user()
    if user.role == "applicant" and app_obj.applicant_id != user.id:
        abort(403)
    if user.role == "officer" and app_obj.assigned_officer_id != user.id:
        abort(403)
    return render_template(
        "applicant/apply.html",
        service=app_obj.service.to_dict(session.get("lang", "en")),
        application_id=app_obj.id,
        read_only=(user.role != "applicant" or app_obj.status in ("submitted", "under_review", "approved", "rejected")),
    )


@pages_bp.route("/demo")
def demo_page():
    demo_app = Application.query.filter_by(reference_no="SS-2026-DEMO01").first()
    return render_template("applicant/demo.html", demo_app_id=demo_app.id if demo_app else None)


@pages_bp.route("/officer")
@role_required("officer", "admin")
def officer_dashboard():
    return render_template("officer/dashboard.html")


@pages_bp.route("/admin")
@role_required("admin")
def admin_dashboard():
    return render_template("admin/dashboard.html")
