import json
from typing import Any, Optional
from flask import has_request_context, request
from sevasetu import db
from sevasetu.models import AuditLog, Notification
from sevasetu.security import redact_sensitive


def log_audit(
    action: str,
    *,
    user=None,
    application=None,
    entity_type: Optional[str] = None,
    entity_id: Any = None,
    original_value: Any = None,
    new_value: Any = None,
    details: Optional[dict] = None,
    commit: bool = False,
) -> AuditLog:
    ip = None
    if has_request_context():
        ip = request.headers.get("X-Forwarded-For", request.remote_addr or "")
        if ip:
            ip = ip.split(",")[0].strip()[:64]

    orig_r = None
    if original_value is not None:
        orig_r = json.dumps(redact_sensitive(original_value), ensure_ascii=False) if isinstance(original_value, (dict, list)) else str(redact_sensitive(str(original_value)))
    new_r = None
    if new_value is not None:
        new_r = json.dumps(redact_sensitive(new_value), ensure_ascii=False) if isinstance(new_value, (dict, list)) else str(redact_sensitive(str(new_value)))

    entry = AuditLog(
        user_id=user.id if user else None,
        user_role=user.role if user else "system",
        application_id=application.id if application else None,
        application_ref=application.reference_no if application else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        original_value_redacted=orig_r,
        new_value_redacted=new_r,
        details_json=json.dumps(redact_sensitive(details or {}), ensure_ascii=False),
        ip_address=ip,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry


def notify_user(
    user_id: int,
    title_en: str,
    message_en: str,
    *,
    application_id: Optional[int] = None,
    level: str = "info",
    title_hi: Optional[str] = None,
    title_te: Optional[str] = None,
    message_hi: Optional[str] = None,
    message_te: Optional[str] = None,
    commit: bool = False,
) -> Notification:
    n = Notification(
        user_id=user_id,
        application_id=application_id,
        level=level,
        title_en=title_en,
        title_hi=title_hi or title_en,
        title_te=title_te or title_en,
        message_en=message_en,
        message_hi=message_hi or message_en,
        message_te=message_te or message_en,
    )
    db.session.add(n)
    if commit:
        db.session.commit()
    return n
