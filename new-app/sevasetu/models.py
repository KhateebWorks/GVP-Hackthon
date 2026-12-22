"""SQLAlchemy ORM models for SevaSetu AI (MySQL & SQLite compatible)."""
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc)


class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(190), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    preferred_language = db.Column(db.String(5), default="en", nullable=False)
    phone = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    role = db.relationship("Role", backref="users")
    applications = db.relationship("Application", backref="user", lazy="dynamic", cascade="all, delete-orphan")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role is not None and self.role.name == "admin"


class ServiceCategory(db.Model):
    __tablename__ = "service_categories"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    icon = db.Column(db.String(60), default="file-text")
    display_order = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    services = db.relationship("Service", backref="category", lazy="dynamic")


class Service(db.Model):
    __tablename__ = "services"
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey("service_categories.id"), nullable=False, index=True)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    name = db.Column(db.String(180), nullable=False)
    short_description = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    eligibility_summary = db.Column(db.Text)
    supported_formats = db.Column(db.String(100), default="pdf,jpg,jpeg,png", nullable=False)
    max_file_size_mb = db.Column(db.Integer, default=5, nullable=False)
    current_version = db.Column(db.Integer, default=1, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    versions = db.relationship("ServiceVersion", backref="service", order_by="ServiceVersion.version_number.desc()", cascade="all, delete-orphan")
    fields = db.relationship("ServiceField", backref="service", order_by="ServiceField.display_order", cascade="all, delete-orphan")
    rules = db.relationship("ValidationRule", backref="service", cascade="all, delete-orphan")
    doc_requirements = db.relationship("DocumentRequirement", backref="service", order_by="DocumentRequirement.display_order", cascade="all, delete-orphan")


class ServiceVersion(db.Model):
    __tablename__ = "service_versions"
    __table_args__ = (db.UniqueConstraint("service_id", "version_number", name="uq_service_version"),)
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    version_number = db.Column(db.Integer, nullable=False)
    change_summary = db.Column(db.String(500), nullable=False)
    effective_date = db.Column(db.DateTime, default=utcnow, nullable=False)
    published_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    config_snapshot = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    admin = db.relationship("User", foreign_keys=[published_by])


class ServiceField(db.Model):
    __tablename__ = "service_fields"
    __table_args__ = (db.UniqueConstraint("service_id", "field_key", name="uq_service_field"),)
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    field_key = db.Column(db.String(100), nullable=False)
    canonical_key = db.Column(db.String(100), index=True)
    label = db.Column(db.String(180), nullable=False)
    field_type = db.Column(db.String(40), default="text", nullable=False)
    section = db.Column(db.String(80), default="Personal Details", nullable=False)
    placeholder = db.Column(db.String(200))
    help_text = db.Column(db.String(400))
    options_json = db.Column(db.JSON)
    is_required = db.Column(db.Boolean, default=True, nullable=False)
    is_sensitive = db.Column(db.Boolean, default=False, nullable=False)
    display_order = db.Column(db.Integer, default=0, nullable=False)


class ValidationRule(db.Model):
    __tablename__ = "validation_rules"
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)
    field_key = db.Column(db.String(100), nullable=False)
    rule_type = db.Column(db.String(60), nullable=False)
    rule_params_json = db.Column(db.JSON)
    severity = db.Column(db.String(20), default="high", nullable=False)
    error_message = db.Column(db.String(400), nullable=False)
    explanation = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True, nullable=False)


class DocumentRequirement(db.Model):
    __tablename__ = "document_requirements"
    __table_args__ = (db.UniqueConstraint("service_id", "doc_type", name="uq_service_doc"),)
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id", ondelete="CASCADE"), nullable=False)
    doc_type = db.Column(db.String(80), nullable=False)
    display_name = db.Column(db.String(180), nullable=False)
    description = db.Column(db.String(400))
    is_mandatory = db.Column(db.Boolean, default=True, nullable=False)
    allowed_formats = db.Column(db.String(100), default="pdf,jpg,jpeg,png", nullable=False)
    max_size_mb = db.Column(db.Integer, default=5, nullable=False)
    expected_canonical_fields_json = db.Column(db.JSON)
    display_order = db.Column(db.Integer, default=0, nullable=False)


class FieldAlias(db.Model):
    __tablename__ = "field_aliases"
    id = db.Column(db.Integer, primary_key=True)
    canonical_key = db.Column(db.String(100), nullable=False, index=True)
    alias_label = db.Column(db.String(180), nullable=False, index=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id", ondelete="CASCADE"))
    doc_type = db.Column(db.String(80))
    confidence = db.Column(db.String(20), default="confirmed", nullable=False)  # confirmed | ambiguous
    alias_version = db.Column(db.Integer, default=1, nullable=False)
    notes = db.Column(db.String(300))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class Application(db.Model):
    __tablename__ = "applications"
    id = db.Column(db.Integer, primary_key=True)
    reference_number = db.Column(db.String(40), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=False, index=True)
    service_version_id = db.Column(db.Integer, db.ForeignKey("service_versions.id", ondelete="SET NULL"))
    rule_version_number = db.Column(db.Integer, default=1, nullable=False)
    status = db.Column(db.String(40), default="draft", nullable=False, index=True)
    readiness_score = db.Column(db.Float, default=0.0, nullable=False)
    readiness_category = db.Column(db.String(60), default="Major Corrections Required", nullable=False)
    last_validated_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    service = db.relationship("Service")
    service_version = db.relationship("ServiceVersion")
    field_values = db.relationship("ApplicationFieldValue", backref="application", cascade="all, delete-orphan")
    documents = db.relationship("UploadedDocument", backref="application", cascade="all, delete-orphan", order_by="UploadedDocument.uploaded_at.desc()")
    sessions = db.relationship("ValidationSession", backref="application", cascade="all, delete-orphan", order_by="ValidationSession.created_at.desc()")
    correction_history = db.relationship("CorrectionHistory", backref="application", cascade="all, delete-orphan", order_by="CorrectionHistory.created_at.desc()")
    reports = db.relationship("ApplicationReport", backref="application", cascade="all, delete-orphan", order_by="ApplicationReport.created_at.desc()")

    def values_dict(self) -> dict:
        return {fv.field_key: (fv.value or "") for fv in self.field_values}


class ApplicationFieldValue(db.Model):
    __tablename__ = "application_field_values"
    __table_args__ = (db.UniqueConstraint("application_id", "field_key", name="uq_app_field"),)
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    field_key = db.Column(db.String(100), nullable=False)
    value = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class UploadedDocument(db.Model):
    __tablename__ = "uploaded_documents"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type = db.Column(db.String(80), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(100), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    file_sha256 = db.Column(db.String(64), nullable=False, index=True)
    page_count = db.Column(db.Integer, default=1, nullable=False)
    quality_status = db.Column(db.String(30), default="pending", nullable=False)  # good | warning | poor | corrupt
    quality_score = db.Column(db.Float)
    quality_issues_json = db.Column(db.JSON)
    ocr_engine = db.Column(db.String(60))
    ocr_confidence = db.Column(db.Float)
    raw_text = db.Column(db.Text)
    is_processed = db.Column(db.Boolean, default=False, nullable=False)
    uploaded_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    extracted_items = db.relationship("ExtractedDocumentData", backref="document", cascade="all, delete-orphan")


class ExtractedDocumentData(db.Model):
    __tablename__ = "extracted_document_data"
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("uploaded_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    original_label = db.Column(db.String(180), nullable=False)
    canonical_key = db.Column(db.String(100), index=True)
    extracted_value = db.Column(db.Text)
    confidence = db.Column(db.Float, default=0.0, nullable=False)
    mapping_status = db.Column(db.String(30), default="mapped", nullable=False)  # mapped | ambiguous | unmapped
    alias_version = db.Column(db.Integer, default=1, nullable=False)
    needs_manual_review = db.Column(db.Boolean, default=False, nullable=False)


class ValidationSession(db.Model):
    __tablename__ = "validation_sessions"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_version_number = db.Column(db.Integer, default=1, nullable=False)
    alias_version_number = db.Column(db.Integer, default=1, nullable=False)
    readiness_score = db.Column(db.Float, default=0.0, nullable=False)
    readiness_category = db.Column(db.String(60), nullable=False)
    score_breakdown_json = db.Column(db.JSON)
    summary_json = db.Column(db.JSON)
    triggered_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    results = db.relationship("ValidationResult", backref="session", cascade="all, delete-orphan")
    comparisons = db.relationship("FieldComparison", backref="session", cascade="all, delete-orphan")
    suggestions = db.relationship("CorrectionSuggestion", backref="session", cascade="all, delete-orphan")


class ValidationResult(db.Model):
    __tablename__ = "validation_results"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("validation_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    field_key = db.Column(db.String(100))
    canonical_key = db.Column(db.String(100))
    category = db.Column(db.String(40), nullable=False)  # field | document | eligibility | banking | cross_doc
    status = db.Column(db.String(30), nullable=False)  # valid | missing | invalid | warning | review | unverified
    severity = db.Column(db.String(20), default="info", nullable=False)  # critical | high | medium | low | info
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    explanation = db.Column(db.Text)
    recommended_action = db.Column(db.Text)
    evidence_json = db.Column(db.JSON)


class FieldComparison(db.Model):
    __tablename__ = "field_comparisons"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("validation_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    comparison_type = db.Column(db.String(30), nullable=False)  # manual_vs_doc | doc_vs_doc | banking
    canonical_key = db.Column(db.String(100), nullable=False)
    source_a_name = db.Column(db.String(150), nullable=False)
    source_a_label = db.Column(db.String(180), nullable=False)
    source_a_value = db.Column(db.Text)
    source_b_name = db.Column(db.String(150), nullable=False)
    source_b_label = db.Column(db.String(180), nullable=False)
    source_b_value = db.Column(db.Text)
    result = db.Column(db.String(30), nullable=False)  # match | mismatch | review | unverified
    similarity_score = db.Column(db.Float)
    mapping_confidence = db.Column(db.String(20), default="confirmed", nullable=False)
    alias_version = db.Column(db.Integer, default=1, nullable=False)
    explanation = db.Column(db.Text)
    recommended_action = db.Column(db.Text)


class CorrectionSuggestion(db.Model):
    __tablename__ = "correction_suggestions"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey("validation_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    field_key = db.Column(db.String(100), nullable=False)
    canonical_key = db.Column(db.String(100))
    current_value = db.Column(db.Text)
    suggested_value = db.Column(db.Text)
    source_document = db.Column(db.String(180))
    error_type = db.Column(db.String(80), nullable=False)
    severity = db.Column(db.String(20), default="medium", nullable=False)
    reason = db.Column(db.Text, nullable=False)
    recommended_action = db.Column(db.Text, nullable=False)
    decision = db.Column(db.String(30), default="pending", nullable=False)  # pending | accepted | rejected | manual_review
    decided_at = db.Column(db.DateTime)


class CorrectionHistory(db.Model):
    __tablename__ = "correction_history"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    suggestion_id = db.Column(db.Integer, db.ForeignKey("correction_suggestions.id", ondelete="SET NULL"))
    field_key = db.Column(db.String(100), nullable=False)
    previous_value = db.Column(db.Text)
    updated_value = db.Column(db.Text)
    source_of_suggestion = db.Column(db.String(180))
    decision = db.Column(db.String(30), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    notes = db.Column(db.String(400))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, index=True)
    application_ref = db.Column(db.String(40))
    user_id = db.Column(db.Integer)
    actor_role = db.Column(db.String(30))
    event_type = db.Column(db.String(80), nullable=False, index=True)
    rule_version_number = db.Column(db.Integer)
    summary = db.Column(db.String(500), nullable=False)
    metadata_json = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)


class ApplicationReport(db.Model):
    __tablename__ = "application_reports"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = db.Column(db.Integer, db.ForeignKey("validation_sessions.id", ondelete="CASCADE"), nullable=False)
    report_number = db.Column(db.String(50), unique=True, nullable=False)
    file_path = db.Column(db.String(300))
    readiness_score = db.Column(db.Float, default=0.0, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    session = db.relationship("ValidationSession")


class Translation(db.Model):
    __tablename__ = "translations"
    __table_args__ = (db.UniqueConstraint("lang_code", "t_key", name="uq_lang_key"),)
    id = db.Column(db.Integer, primary_key=True)
    lang_code = db.Column(db.String(5), nullable=False, index=True)
    t_key = db.Column(db.String(150), nullable=False)
    t_value = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(60), default="ui", nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)
