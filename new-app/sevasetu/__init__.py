"""Flask Application Factory for SevaSetu AI."""
import os
from pathlib import Path

from flask import Flask, render_template
from flask_login import LoginManager

from config import CONFIG_MAP
from sevasetu.engine.validator import mask_account_number
from sevasetu.i18n import (
    LANG_NAMES,
    get_current_lang,
    translate,
    translate_badge,
    translate_category,
    translate_comparison,
    translate_doc_name,
    translate_service,
    translate_suggestion,
    translate_validation_result,
)
from sevasetu.models import Translation, User, db
from sevasetu.seed import seed_database

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def create_app(config_name: str | None = None) -> Flask:
    env = config_name or os.environ.get("FLASK_ENV", "development")
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).resolve().parent.parent / "templates"),
        static_folder=str(Path(__file__).resolve().parent.parent / "static"),
    )
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    # Ensure required directories exist
    for folder in (
        Path(app.config["UPLOAD_FOLDER"]),
        Path(app.config["REPORT_FOLDER"]),
        Path(app.root_path).parent / "instance",
    ):
        folder.mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    # Jinja filters & globals
    app.jinja_env.filters["mask_acct"] = mask_account_number

    @app.context_processor
    def inject_globals():
        lang = get_current_lang()
        db_overrides = {}
        try:
            rows = Translation.query.filter_by(lang_code=lang).all()
            db_overrides = {r.t_key: r.t_value for r in rows}
        except Exception:
            pass
        return {
            "t": lambda k: translate(k, lang, db_overrides),
            "tr_badge": lambda v: translate_badge(v, lang),
            "tr_category": lambda c: translate_category(c, lang),
            "tr_service": lambda s: translate_service(s, lang),
            "tr_doc_name": lambda d: translate_doc_name(d, lang),
            "tr_suggestion": lambda s: translate_suggestion(s, lang),
            "tr_comparison": lambda c: translate_comparison(c, lang),
            "tr_result": lambda r: translate_validation_result(r, lang),
            "current_lang": lang,
            "lang_names": LANG_NAMES,
        }

    # Security headers
    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Register Blueprints
    from sevasetu.routes.admin import admin_bp
    from sevasetu.routes.api import api_bp
    from sevasetu.routes.auth import auth_bp
    from sevasetu.routes.dashboard import dashboard_bp
    from sevasetu.routes.public import public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    # Error handlers
    @app.errorhandler(403)
    def err_403(_):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def err_404(_):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def err_413(_):
        return render_template("errors/500.html", message="Uploaded file exceeds the maximum allowed size."), 413

    @app.errorhandler(500)
    def err_500(_):
        return render_template("errors/500.html", message="An unexpected error occurred. Please try again."), 500

    with app.app_context():
        db.create_all()
        seed_database(enable_demo_users=app.config.get("ENABLE_DEMO_USERS", True))

    return app
