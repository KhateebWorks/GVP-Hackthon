import json
from datetime import datetime, timezone
from sevasetu import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Department(db.Model):
    __tablename__ = "departments"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description or "",
        }


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="applicant")  # applicant | officer | admin
    preferred_language = db.Column(db.String(5), nullable=False, default="en")
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    department = db.relationship("Department", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone or "",
            "role": self.role,
            "preferred_language": self.preferred_language,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Service(db.Model):
    __tablename__ = "services"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), unique=True, nullable=False)
    name_en = db.Column(db.String(160), nullable=False)
    name_hi = db.Column(db.String(160), nullable=False)
    name_te = db.Column(db.String(160), nullable=False)
    description_en = db.Column(db.Text, nullable=False)
    description_hi = db.Column(db.Text, nullable=True)
    description_te = db.Column(db.Text, nullable=True)
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=True)
    requires_banking = db.Column(db.Boolean, default=False, nullable=False)
    has_application_fee = db.Column(db.Boolean, default=False, nullable=False)
    fee_amount_inr = db.Column(db.Float, default=0.0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_demo_config = db.Column(db.Boolean, default=True, nullable=False)
    fields_schema_json = db.Column(db.Text, nullable=False, default="[]")
    required_docs_json = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    department = db.relationship("Department", lazy="joined")

    def fields_schema(self):
        try:
            return json.loads(self.fields_schema_json or "[]")
        except Exception:
            return []

    def required_docs(self):
        try:
            return json.loads(self.required_docs_json or "[]")
        except Exception:
            return []

    def localized_name(self, lang="en"):
        return getattr(self, f"name_{lang}", None) or self.name_en

    def localized_description(self, lang="en"):
        return getattr(self, f"description_{lang}", None) or self.description_en

    def to_dict(self, lang="en"):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.localized_name(lang),
            "name_en": self.name_en,
            "name_hi": self.name_hi,
            "name_te": self.name_te,
            "description": self.localized_description(lang),
            "description_en": self.description_en,
            "description_hi": self.description_hi or self.description_en,
            "description_te": self.description_te or self.description_en,
            "department_id": self.department_id,
            "department_name": self.department.name if self.department else None,
            "requires_banking": self.requires_banking,
            "has_application_fee": self.has_application_fee,
            "fee_amount_inr": float(self.fee_amount_inr or 0.0),
            "is_active": self.is_active,
            "is_demo_config": self.is_demo_config,
            "fields_schema": self.fields_schema(),
            "required_docs": self.required_docs(),
        }


class ValidationRule(db.Model):
    __tablename__ = "validation_rules"
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=True)  # NULL = global
    rule_code = db.Column(db.String(80), unique=True, nullable=False)
    category = db.Column(db.String(40), nullable=False)  # missing|format|inconsistency|data_entry|document|banking|anomaly
    field_name = db.Column(db.String(80), nullable=False)
    rule_type = db.Column(db.String(40), nullable=False)  # required|regex|range|date_format|compare_field|compare_doc|expiry|custom_min_len|ifsc|account_len
    params_json = db.Column(db.Text, nullable=False, default="{}")
    severity = db.Column(db.String(20), nullable=False, default="error")  # info|warning|error|critical
    message_en = db.Column(db.Text, nullable=False)
    message_hi = db.Column(db.Text, nullable=True)
    message_te = db.Column(db.Text, nullable=True)
    suggestion_en = db.Column(db.Text, nullable=True)
    suggestion_hi = db.Column(db.Text, nullable=True)
    suggestion_te = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_demo_rule = db.Column(db.Boolean, default=True, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    def params(self):
        try:
            return json.loads(self.params_json or "{}")
        except Exception:
            return {}

    def to_dict(self):
        return {
            "id": self.id,
            "service_id": self.service_id,
            "rule_code": self.rule_code,
            "category": self.category,
            "field_name": self.field_name,
            "rule_type": self.rule_type,
            "params": self.params(),
            "severity": self.severity,
            "message_en": self.message_en,
            "message_hi": self.message_hi or self.message_en,
            "message_te": self.message_te or self.message_en,
            "suggestion_en": self.suggestion_en or "",
            "suggestion_hi": self.suggestion_hi or self.suggestion_en or "",
            "suggestion_te": self.suggestion_te or self.suggestion_en or "",
            "is_active": self.is_active,
            "is_demo_rule": self.is_demo_rule,
        }


class BankIfscReference(db.Model):
    __tablename__ = "bank_ifsc_reference"
    id = db.Column(db.Integer, primary_key=True)
    ifsc_code = db.Column(db.String(11), unique=True, nullable=False, index=True)
    bank_name = db.Column(db.String(160), nullable=False)
    branch_name = db.Column(db.String(160), nullable=False)
    city = db.Column(db.String(100), nullable=True)
    state = db.Column(db.String(100), nullable=True)

    def to_dict(self):
        return {
            "ifsc_code": self.ifsc_code,
            "bank_name": self.bank_name,
            "branch_name": self.branch_name,
            "city": self.city or "",
            "state": self.state or "",
        }


class Application(db.Model):
    __tablename__ = "applications"
    id = db.Column(db.Integer, primary_key=True)
    reference_no = db.Column(db.String(40), unique=True, nullable=False, index=True)
    applicant_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=False)
    assigned_officer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    status = db.Column(db.String(30), nullable=False, default="draft", index=True)
    form_data_json = db.Column(db.Text, nullable=False, default="{}")
    language_used = db.Column(db.String(5), nullable=False, default="en")
    readiness_score = db.Column(db.Float, nullable=False, default=0.0)
    readiness_breakdown_json = db.Column(db.Text, nullable=True)
    validation_acknowledged = db.Column(db.Boolean, default=False, nullable=False)
    acknowledged_at = db.Column(db.DateTime, nullable=True)
    is_synthetic_demo = db.Column(db.Boolean, default=False, nullable=False)
    duplicate_flag = db.Column(db.Boolean, default=False, nullable=False)
    duplicate_matches_json = db.Column(db.Text, nullable=True)
    initial_issue_count = db.Column(db.Integer, nullable=True)
    latest_issue_count = db.Column(db.Integer, nullable=False, default=0)
    officer_remarks = db.Column(db.Text, nullable=True)
    submitted_at = db.Column(db.DateTime, nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)
    retention_expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    applicant = db.relationship("User", foreign_keys=[applicant_id], lazy="joined")
    officer = db.relationship("User", foreign_keys=[assigned_officer_id], lazy="joined")
    service = db.relationship("Service", lazy="joined")
    documents = db.relationship("ApplicationDocument", backref="application", cascade="all, delete-orphan", lazy="select")
    banking = db.relationship("BankingRecord", backref="application", uselist=False, cascade="all, delete-orphan", lazy="joined")

    def form_data(self):
        try:
            return json.loads(self.form_data_json or "{}")
        except Exception:
            return {}

    def readiness_breakdown(self):
        try:
            return json.loads(self.readiness_breakdown_json or "{}")
        except Exception:
            return {}

    def duplicate_matches(self):
        try:
            return json.loads(self.duplicate_matches_json or "[]")
        except Exception:
            return []

    def to_summary(self, lang="en"):
        return {
            "id": self.id,
            "reference_no": self.reference_no,
            "applicant_id": self.applicant_id,
            "applicant_name": self.applicant.full_name if self.applicant else "",
            "applicant_email": self.applicant.email if self.applicant else "",
            "service_id": self.service_id,
            "service_code": self.service.code if self.service else "",
            "service_name": self.service.localized_name(lang) if self.service else "",
            "department_name": self.service.department.name if self.service and self.service.department else "",
            "assigned_officer_id": self.assigned_officer_id,
            "assigned_officer_name": self.officer.full_name if self.officer else "Unassigned",
            "status": self.status,
            "language_used": self.language_used,
            "readiness_score": round(float(self.readiness_score or 0.0), 1),
            "validation_acknowledged": self.validation_acknowledged,
            "is_synthetic_demo": self.is_synthetic_demo,
            "duplicate_flag": self.duplicate_flag,
            "initial_issue_count": self.initial_issue_count,
            "latest_issue_count": self.latest_issue_count,
            "banking_status": self.banking.verification_status if self.banking else ("Not Required" if self.service and not self.service.requires_banking else "Not Started"),
            "requires_banking": bool(self.service.requires_banking) if self.service else False,
            "has_application_fee": bool(self.service.has_application_fee) if self.service else False,
            "fee_amount_inr": float(self.service.fee_amount_inr or 0.0) if self.service else 0.0,
            "doc_count": len(self.documents),
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ApplicationDocument(db.Model):
    __tablename__ = "application_documents"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, index=True)
    doc_type = db.Column(db.String(60), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    mime_type = db.Column(db.String(100), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    sha256_hash = db.Column(db.String(64), nullable=False, index=True)
    is_valid_format = db.Column(db.Boolean, default=True, nullable=False)
    is_readable = db.Column(db.Boolean, default=True, nullable=False)
    readability_score = db.Column(db.Float, default=0.0, nullable=False)
    ocr_engine = db.Column(db.String(60), nullable=True)
    ocr_status = db.Column(db.String(40), nullable=False, default="pending")
    detected_doc_class = db.Column(db.String(60), nullable=True)
    extracted_text = db.Column(db.Text, nullable=True)
    extracted_fields_json = db.Column(db.Text, nullable=True, default="{}")
    confirmed_fields_json = db.Column(db.Text, nullable=True, default="{}")
    applicant_confirmed_ocr = db.Column(db.Boolean, default=False, nullable=False)
    expiry_date = db.Column(db.Date, nullable=True)
    is_expired = db.Column(db.Boolean, default=False, nullable=False)
    is_duplicate = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def extracted_fields(self):
        try:
            return json.loads(self.extracted_fields_json or "{}")
        except Exception:
            return {}

    def confirmed_fields(self):
        try:
            return json.loads(self.confirmed_fields_json or "{}")
        except Exception:
            return {}

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "doc_type": self.doc_type,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size_bytes": self.file_size_bytes,
            "sha256_hash": self.sha256_hash,
            "is_valid_format": self.is_valid_format,
            "is_readable": self.is_readable,
            "readability_score": round(float(self.readability_score or 0.0), 1),
            "ocr_engine": self.ocr_engine or "",
            "ocr_status": self.ocr_status,
            "detected_doc_class": self.detected_doc_class or "unknown",
            "extracted_text": self.extracted_text or "",
            "extracted_fields": self.extracted_fields(),
            "confirmed_fields": self.confirmed_fields(),
            "applicant_confirmed_ocr": self.applicant_confirmed_ocr,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "is_expired": self.is_expired,
            "is_duplicate": self.is_duplicate,
            "preview_url": f"/api/applications/{self.application_id}/documents/{self.id}/file",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ValidationRun(db.Model):
    __tablename__ = "validation_runs"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, index=True)
    run_number = db.Column(db.Integer, nullable=False, default=1)
    triggered_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    readiness_score = db.Column(db.Float, nullable=False, default=0.0)
    breakdown_json = db.Column(db.Text, nullable=True)
    total_issues = db.Column(db.Integer, nullable=False, default=0)
    critical_count = db.Column(db.Integer, nullable=False, default=0)
    error_count = db.Column(db.Integer, nullable=False, default=0)
    warning_count = db.Column(db.Integer, nullable=False, default=0)
    info_count = db.Column(db.Integer, nullable=False, default=0)
    resolved_since_initial = db.Column(db.Integer, nullable=False, default=0)
    summary_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    issues = db.relationship("ValidationIssue", backref="run", cascade="all, delete-orphan", lazy="select")

    def to_dict(self, lang="en", include_issues=True):
        data = {
            "id": self.id,
            "application_id": self.application_id,
            "run_number": self.run_number,
            "readiness_score": round(float(self.readiness_score or 0.0), 1),
            "breakdown": json.loads(self.breakdown_json or "{}"),
            "total_issues": self.total_issues,
            "critical_count": self.critical_count,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "resolved_since_initial": self.resolved_since_initial,
            "summary": json.loads(self.summary_json or "{}"),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_issues:
            data["issues"] = [iss.to_dict(lang) for iss in self.issues]
        return data


class ValidationIssue(db.Model):
    __tablename__ = "validation_issues"
    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.Integer, db.ForeignKey("validation_runs.id"), nullable=False, index=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, index=True)
    issue_key = db.Column(db.String(120), nullable=False)
    field_name = db.Column(db.String(80), nullable=False)
    entered_value = db.Column(db.Text, nullable=True)
    extracted_value = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(40), nullable=False)
    severity = db.Column(db.String(20), nullable=False)
    detection_method = db.Column(db.String(40), nullable=False)
    rule_code = db.Column(db.String(80), nullable=False)
    certainty_label = db.Column(db.String(40), nullable=False)
    confidence = db.Column(db.Float, nullable=True)
    explanation_en = db.Column(db.Text, nullable=False)
    explanation_hi = db.Column(db.Text, nullable=True)
    explanation_te = db.Column(db.Text, nullable=True)
    suggestion_en = db.Column(db.Text, nullable=True)
    suggestion_hi = db.Column(db.Text, nullable=True)
    suggestion_te = db.Column(db.Text, nullable=True)
    resolution_status = db.Column(db.String(20), nullable=False, default="open")
    applicant_confirmed_value = db.Column(db.Text, nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self, lang="en"):
        return {
            "id": self.id,
            "run_id": self.run_id,
            "application_id": self.application_id,
            "issue_key": self.issue_key,
            "field_name": self.field_name,
            "entered_value": self.entered_value,
            "extracted_value": self.extracted_value,
            "category": self.category,
            "severity": self.severity,
            "detection_method": self.detection_method,
            "rule_code": self.rule_code,
            "certainty_label": self.certainty_label,
            "confidence": round(float(self.confidence), 2) if self.confidence is not None else None,
            "explanation": getattr(self, f"explanation_{lang}", None) or self.explanation_en,
            "explanation_en": self.explanation_en,
            "suggestion": getattr(self, f"suggestion_{lang}", None) or self.suggestion_en or "",
            "suggestion_en": self.suggestion_en or "",
            "resolution_status": self.resolution_status,
            "applicant_confirmed_value": self.applicant_confirmed_value,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
        }


class CorrectionHistory(db.Model):
    __tablename__ = "correction_history"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, index=True)
    issue_id = db.Column(db.Integer, db.ForeignKey("validation_issues.id"), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    field_name = db.Column(db.String(80), nullable=False)
    original_value = db.Column(db.Text, nullable=True)
    suggested_value = db.Column(db.Text, nullable=True)
    confirmed_value = db.Column(db.Text, nullable=True)
    action = db.Column(db.String(30), nullable=False)  # accepted|rejected|edited|ocr_confirmed|smart_fill
    explicit_confirmation = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "issue_id": self.issue_id,
            "user_name": self.user.full_name if self.user else "",
            "field_name": self.field_name,
            "original_value": self.original_value,
            "suggested_value": self.suggested_value,
            "confirmed_value": self.confirmed_value,
            "action": self.action,
            "explicit_confirmation": self.explicit_confirmation,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class BankingRecord(db.Model):
    __tablename__ = "banking_records"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), unique=True, nullable=False)
    account_holder_name = db.Column(db.String(160), nullable=True)
    bank_name = db.Column(db.String(160), nullable=True)
    branch_name = db.Column(db.String(160), nullable=True)
    account_number_encrypted = db.Column(db.Text, nullable=True)
    account_number_masked = db.Column(db.String(40), nullable=True)
    account_number_last4 = db.Column(db.String(4), nullable=True)
    confirm_matched = db.Column(db.Boolean, default=False, nullable=False)
    ifsc_code = db.Column(db.String(11), nullable=True)
    account_type = db.Column(db.String(30), nullable=True)
    consent_given = db.Column(db.Boolean, default=False, nullable=False)
    consent_timestamp = db.Column(db.DateTime, nullable=True)
    basic_format_status = db.Column(db.String(40), nullable=False, default="pending")
    name_match_score = db.Column(db.Float, nullable=True)
    name_match_status = db.Column(db.String(40), nullable=False, default="pending")
    verification_status = db.Column(db.String(50), nullable=False, default="Not Started")
    is_simulated_mode = db.Column(db.Boolean, default=True, nullable=False)
    provider_name = db.Column(db.String(80), nullable=True)
    verification_reference_id = db.Column(db.String(100), nullable=True)
    provider_response_json = db.Column(db.Text, nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "account_holder_name": self.account_holder_name or "",
            "bank_name": self.bank_name or "",
            "branch_name": self.branch_name or "",
            "account_number_masked": self.account_number_masked or "",
            "account_number_last4": self.account_number_last4 or "",
            "confirm_matched": self.confirm_matched,
            "ifsc_code": self.ifsc_code or "",
            "account_type": self.account_type or "",
            "consent_given": self.consent_given,
            "consent_timestamp": self.consent_timestamp.isoformat() if self.consent_timestamp else None,
            "basic_format_status": self.basic_format_status,
            "name_match_score": round(float(self.name_match_score), 2) if self.name_match_score is not None else None,
            "name_match_status": self.name_match_status,
            "verification_status": self.verification_status,
            "is_simulated_mode": self.is_simulated_mode,
            "provider_name": self.provider_name or "",
            "verification_reference_id": self.verification_reference_id or "",
            "provider_response": json.loads(self.provider_response_json) if self.provider_response_json else None,
            "verified_at": self.verified_at.isoformat() if self.verified_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class BankVerificationLog(db.Model):
    __tablename__ = "bank_verification_logs"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, index=True)
    banking_record_id = db.Column(db.Integer, db.ForeignKey("banking_records.id"), nullable=False)
    requested_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    mode = db.Column(db.String(30), nullable=False)  # simulated|sandbox
    reference_id = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(50), nullable=False)
    name_match_score = db.Column(db.Float, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    response_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "mode": self.mode,
            "reference_id": self.reference_id,
            "status": self.status,
            "name_match_score": round(float(self.name_match_score), 2) if self.name_match_score is not None else None,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PaymentTransaction(db.Model):
    __tablename__ = "payment_transactions"
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=False)
    idempotency_key = db.Column(db.String(120), unique=True, nullable=False)
    gateway = db.Column(db.String(40), nullable=False, default="razorpay_test")
    is_simulated = db.Column(db.Boolean, default=False, nullable=False)
    razorpay_order_id = db.Column(db.String(100), unique=True, nullable=True)
    razorpay_payment_id = db.Column(db.String(100), unique=True, nullable=True)
    amount_inr = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), nullable=False, default="INR")
    status = db.Column(db.String(30), nullable=False, default="created")
    receipt_no = db.Column(db.String(60), unique=True, nullable=False)
    signature_verified = db.Column(db.Boolean, default=False, nullable=False)
    webhook_verified = db.Column(db.Boolean, default=False, nullable=False)
    failure_reason = db.Column(db.Text, nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    service = db.relationship("Service", lazy="joined")
    application = db.relationship("Application", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "application_ref": self.application.reference_no if self.application else "",
            "service_name": self.service.name_en if self.service else "",
            "idempotency_key": self.idempotency_key,
            "gateway": self.gateway,
            "is_simulated": self.is_simulated,
            "razorpay_order_id": self.razorpay_order_id or "",
            "razorpay_payment_id": self.razorpay_payment_id or "",
            "amount_inr": float(self.amount_inr or 0.0),
            "currency": self.currency,
            "status": self.status,
            "receipt_no": self.receipt_no,
            "signature_verified": self.signature_verified,
            "webhook_verified": self.webhook_verified,
            "failure_reason": self.failure_reason or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ConsentRecord(db.Model):
    __tablename__ = "consent_records"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=True)
    consent_type = db.Column(db.String(60), nullable=False)
    consent_text = db.Column(db.Text, nullable=False)
    granted = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "consent_type": self.consent_type,
            "consent_text": self.consent_text,
            "granted": self.granted,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
        }


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=True)
    level = db.Column(db.String(20), nullable=False, default="info")
    title_en = db.Column(db.String(180), nullable=False)
    title_hi = db.Column(db.String(180), nullable=True)
    title_te = db.Column(db.String(180), nullable=True)
    message_en = db.Column(db.Text, nullable=False)
    message_hi = db.Column(db.Text, nullable=True)
    message_te = db.Column(db.Text, nullable=True)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def to_dict(self, lang="en"):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "level": self.level,
            "title": getattr(self, f"title_{lang}", None) or self.title_en,
            "message": getattr(self, f"message_{lang}", None) or self.message_en,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=utcnow, nullable=False, index=True)
    user_id = db.Column(db.Integer, nullable=True)
    user_role = db.Column(db.String(30), nullable=True)
    application_id = db.Column(db.Integer, nullable=True, index=True)
    application_ref = db.Column(db.String(40), nullable=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(60), nullable=True)
    entity_id = db.Column(db.String(60), nullable=True)
    original_value_redacted = db.Column(db.Text, nullable=True)
    new_value_redacted = db.Column(db.Text, nullable=True)
    details_json = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "user_id": self.user_id,
            "user_role": self.user_role or "system",
            "application_id": self.application_id,
            "application_ref": self.application_ref or "",
            "action": self.action,
            "entity_type": self.entity_type or "",
            "entity_id": self.entity_id or "",
            "original_value_redacted": self.original_value_redacted,
            "new_value_redacted": self.new_value_redacted,
            "details": json.loads(self.details_json or "{}"),
            "ip_address": self.ip_address or "",
        }
