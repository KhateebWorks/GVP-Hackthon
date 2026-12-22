"""Public marketing & service discovery routes."""
from flask import Blueprint, redirect, render_template, request, session, url_for

from sevasetu.models import Service, ServiceCategory

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def home():
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.display_order).all()
    featured_services = Service.query.filter_by(is_active=True).limit(6).all()
    return render_template("public/home.html", categories=categories, featured_services=featured_services)


@public_bp.route("/services")
def services():
    q = (request.args.get("q") or "").strip().lower()
    cat_slug = (request.args.get("category") or "").strip()
    categories = ServiceCategory.query.filter_by(is_active=True).order_by(ServiceCategory.display_order).all()
    query = Service.query.filter_by(is_active=True)
    if cat_slug:
        cat = ServiceCategory.query.filter_by(slug=cat_slug).first()
        if cat:
            query = query.filter_by(category_id=cat.id)
    all_services = query.order_by(Service.name).all()
    if q:
        all_services = [
            s for s in all_services
            if q in s.name.lower() or q in s.short_description.lower() or q in (s.description or "").lower()
        ]
    return render_template("public/services.html", categories=categories, services=all_services, q=q, selected_cat=cat_slug)


@public_bp.route("/how-it-works")
def how_it_works():
    return render_template("public/how_it_works.html")


@public_bp.route("/features")
def features():
    return render_template("public/features.html")


@public_bp.route("/about")
def about():
    return render_template("public/about.html")


@public_bp.route("/lang/<lang_code>")
def set_language(lang_code):
    if lang_code in ("en", "te", "hi"):
        session["lang"] = lang_code
    next_url = request.referrer or url_for("public.home")
    return redirect(next_url)
