"""Authentication & user account settings routes."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from sevasetu.models import Role, User, db
from sevasetu.services import log_audit

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        if not full_name or not email or not password:
            flash("Full name, email, and password are required.", "danger")
            return render_template("auth/register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("auth/register.html")
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "warning")
            return render_template("auth/register.html")

        citizen_role = Role.query.filter_by(name="citizen").first()
        user = User(role_id=citizen_role.id, full_name=full_name, email=email, phone=phone)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        log_audit("user_registered", f"New user account registered: {email}.", user=user)
        db.session.commit()
        login_user(user)
        flash("Welcome to SevaSetu AI! Your account is ready.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.query.filter_by(email=email, is_active=True).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html")
        login_user(user)
        session["lang"] = user.preferred_language or "en"
        log_audit("user_login", f"User logged in: {user.email}.", user=user)
        db.session.commit()
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("admin.index") if user.is_admin else url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("public.home"))


@auth_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        current_user.full_name = (request.form.get("full_name") or current_user.full_name).strip()
        current_user.phone = (request.form.get("phone") or "").strip()
        lang = request.form.get("preferred_language") or "en"
        if lang in ("en", "te", "hi"):
            current_user.preferred_language = lang
            session["lang"] = lang
        new_pw = request.form.get("new_password") or ""
        if new_pw:
            if len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
                return render_template("auth/settings.html")
            current_user.set_password(new_pw)
        db.session.commit()
        flash("Account settings updated.", "success")
        return redirect(url_for("auth.settings"))
    return render_template("auth/settings.html")
