import re
from flask import Blueprint, jsonify, redirect, request, session, url_for
from sevasetu import db
from sevasetu.audit import log_audit
from sevasetu.models import User
from sevasetu.security import (
    ensure_csrf_token,
    get_current_user,
    hash_password,
    safe_strip,
    verify_password,
)

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


@auth_bp.route("/api/auth/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or request.form.to_dict()
    full_name = safe_strip(data.get("full_name"), 140)
    email = safe_strip(data.get("email"), 180).lower()
    phone = safe_strip(data.get("phone"), 20)
    password = data.get("password") or ""
    lang = data.get("preferred_language", "en")
    if lang not in ("en", "hi", "te"):
        lang = "en"

    if len(full_name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400
    if not EMAIL_RE.match(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters long."}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    # Self-registration is always restricted to citizen/applicant role
    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        password_hash=hash_password(password),
        role="applicant",
        preferred_language=lang,
    )
    db.session.add(user)
    db.session.flush()
    log_audit("user_registered", user=user, entity_type="user", entity_id=user.id, details={"role": "applicant"})
    db.session.commit()

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["lang"] = lang
    ensure_csrf_token()
    return jsonify({"user": user.to_dict(), "redirect": url_for("pages.applicant_dashboard")}), 201


@auth_bp.route("/api/auth/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or request.form.to_dict()
    email = safe_strip(data.get("email"), 180).lower()
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if not user or not user.is_active or not verify_password(user.password_hash, password):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["lang"] = user.preferred_language or "en"
    ensure_csrf_token()
    log_audit("user_login", user=user, entity_type="user", entity_id=user.id, commit=True)

    target = {
        "admin": url_for("pages.admin_dashboard"),
        "officer": url_for("pages.officer_dashboard"),
    }.get(user.role, url_for("pages.applicant_dashboard"))

    return jsonify({"user": user.to_dict(), "redirect": target})


@auth_bp.route("/api/auth/logout", methods=["POST"])
def api_logout():
    user = get_current_user()
    if user:
        log_audit("user_logout", user=user, entity_type="user", entity_id=user.id, commit=True)
    session.clear()
    ensure_csrf_token()
    return jsonify({"ok": True, "redirect": url_for("pages.index")})


@auth_bp.route("/logout", methods=["GET"])
def logout_redirect():
    session.clear()
    return redirect(url_for("pages.index"))


@auth_bp.route("/api/auth/me", methods=["GET"])
def api_me():
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None}), 200
    return jsonify({"authenticated": True, "user": user.to_dict()})


@auth_bp.route("/api/language", methods=["POST"])
def api_set_language():
    data = request.get_json(silent=True) or {}
    lang = data.get("lang", "en")
    if lang not in ("en", "hi", "te"):
        return jsonify({"error": "Unsupported language."}), 400
    session["lang"] = lang
    user = get_current_user()
    if user:
        user.preferred_language = lang
        db.session.commit()
    return jsonify({"ok": True, "lang": lang})
