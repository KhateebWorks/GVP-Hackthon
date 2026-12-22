import os
import secrets
from pathlib import Path
from flask import Flask, jsonify, render_template, request, session
from flask_sqlalchemy import SQLAlchemy
from config import Config

db = SQLAlchemy()


def create_app(config_class=Config):
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent.parent / "templates"),
        static_folder=str(Path(__file__).resolve().parent.parent / "static"),
    )
    app.config.from_object(config_class)

    # Ensure required directories exist
    instance_dir = Path(app.root_path).parent / "instance"
    instance_dir.mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    from sevasetu import models  # noqa: F401
    from sevasetu.security import (
        check_rate_limit,
        ensure_csrf_token,
        get_current_user,
        init_cipher,
        verify_csrf_request,
    )
    from sevasetu.i18n import get_translations, t

    init_cipher(app.config["SECRET_KEY"], app.config.get("ENCRYPTION_KEY", ""))

    # Configure optional Tesseract binary path
    tcmd = app.config.get("TESSERACT_CMD")
    if tcmd:
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = tcmd
        except Exception:
            pass

    @app.before_request
    def _security_and_session():
        # Assign language default
        if "lang" not in session:
            session["lang"] = app.config["DEFAULT_LANGUAGE"]
        ensure_csrf_token()

        # Skip rate limit for static files
        if request.endpoint == "static":
            return None

        # Rate limiting
        is_auth = request.path.startswith("/api/auth/") or request.path in ("/login", "/register")
        limit = app.config["AUTH_RATE_LIMIT_PER_MIN"] if is_auth else app.config["RATE_LIMIT_REQUESTS_PER_MIN"]
        allowed, retry_after = check_rate_limit(
            f"{request.remote_addr or 'local'}:{'auth' if is_auth else 'gen'}",
            limit,
        )
        if not allowed:
            return jsonify({"error": "Rate limit exceeded. Please retry shortly.", "retry_after": retry_after}), 429

        # CSRF protection for state-changing requests (except external signed webhooks)
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not request.path.startswith("/api/webhooks/"):
                if not verify_csrf_request():
                    return jsonify({"error": "Invalid or missing CSRF token."}), 403
        return None

    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://checkout.razorpay.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
            "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net data:; "
            "img-src 'self' data: blob:; "
            "frame-src 'self' https://api.razorpay.com; "
            "connect-src 'self' https://api.razorpay.com https://lumberjack.razorpay.com;"
        )
        return response

    @app.context_processor
    def _inject_globals():
        lang = session.get("lang", "en")
        if lang not in app.config["SUPPORTED_LANGUAGES"]:
            lang = "en"
        user = get_current_user()
        return {
            "app_name": app.config["APP_NAME"],
            "app_tagline": app.config["APP_TAGLINE"],
            "current_user": user,
            "csrf_token": ensure_csrf_token(),
            "lang": lang,
            "tr": lambda key, default=None: t(key, lang, default),
            "i18n_bundle": get_translations(lang),
        }

    # Register blueprints
    from sevasetu.routes.pages import pages_bp
    from sevasetu.routes.auth import auth_bp
    from sevasetu.routes.applicant_api import applicant_api_bp
    from sevasetu.routes.officer_api import officer_api_bp
    from sevasetu.routes.admin_api import admin_api_bp
    from sevasetu.routes.webhook_api import webhook_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(applicant_api_bp)
    app.register_blueprint(officer_api_bp)
    app.register_blueprint(admin_api_bp)
    app.register_blueprint(webhook_bp)

    @app.errorhandler(403)
    def forbidden(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Access denied."}), 403
        return render_template("errors/error.html", code=403, title="Access Denied", message="You do not have permission to view this resource."), 403

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("errors/error.html", code=404, title="Page Not Found", message="The requested resource could not be found."), 404

    @app.errorhandler(413)
    def file_too_large(e):
        return jsonify({"error": f"Uploaded file exceeds the {app.config['MAX_UPLOAD_MB']} MB limit."}), 413

    @app.errorhandler(500)
    def server_error(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "An unexpected server error occurred."}), 500
        return render_template("errors/error.html", code=500, title="Server Error", message="An unexpected error occurred. Please try again."), 500

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            from sevasetu.seed import seed_if_empty
            seed_if_empty()

    return app
