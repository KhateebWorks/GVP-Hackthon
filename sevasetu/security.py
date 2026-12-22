import base64
import hashlib
import hmac
import re
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from typing import Any, Optional

from cryptography.fernet import Fernet, InvalidToken
from flask import abort, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

_fernet: Optional[Fernet] = None
_rate_buckets: dict[str, deque] = defaultdict(deque)

# Keys whose values must NEVER be persisted or logged in plain text
SENSITIVE_KEY_PATTERNS = re.compile(
    r"^(password|passwd|pwd|secret|token|otp|cvv|pin|atm_pin|upi_pin|card_number|account_number|confirm_account_number|api_key)$",
    re.IGNORECASE,
)


def init_cipher(secret_key: str, explicit_fernet_key: str = "") -> None:
    global _fernet
    if explicit_fernet_key:
        _fernet = Fernet(explicit_fernet_key.encode("utf-8"))
    else:
        digest = hashlib.sha256(f"sevasetu-fernet:{secret_key}".encode("utf-8")).digest()
        _fernet = Fernet(base64.urlsafe_b64encode(digest))


def encrypt_value(value: Optional[str]) -> Optional[str]:
    if value is None or value == "":
        return None
    if _fernet is None:
        raise RuntimeError("Cipher not initialized.")
    return _fernet.encrypt(str(value).encode("utf-8")).decode("utf-8")


def decrypt_value(token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    if _fernet is None:
        raise RuntimeError("Cipher not initialized.")
    try:
        return _fernet.decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None


def mask_account_number(acc: Optional[str]) -> str:
    digits = re.sub(r"\s+", "", str(acc or ""))
    if not digits:
        return ""
    if len(digits) <= 4:
        return "*" * len(digits)
    return "•" * (len(digits) - 4) + digits[-4:]


def redact_sensitive(data: Any) -> Any:
    """Recursively redact sensitive keys and long account-like digit sequences from logs."""
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            key_s = str(k)
            if SENSITIVE_KEY_PATTERNS.search(key_s):
                if "account_number" in key_s.lower() and isinstance(v, str) and len(re.sub(r"\D", "", v)) >= 6:
                    cleaned[key_s] = mask_account_number(v)
                else:
                    cleaned[key_s] = "[REDACTED]"
            else:
                cleaned[key_s] = redact_sensitive(v)
        return cleaned
    if isinstance(data, list):
        return [redact_sensitive(x) for x in data]
    if isinstance(data, str):
        # Mask sequences of 12-18 digits that look like bank accounts / cards
        return re.sub(r"\b(\d{4,14})(\d{4})\b", lambda m: "•" * len(m.group(1)) + m.group(2), data)
    return data


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt", salt_length=16)


def verify_password(password_hash: str, password: str) -> bool:
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def ensure_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def verify_csrf_request() -> bool:
    expected = session.get("csrf_token", "")
    if not expected:
        return False
    supplied = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf_token")
        or (request.get_json(silent=True) or {}).get("csrf_token")
        or ""
    )
    return bool(supplied) and hmac.compare_digest(str(expected), str(supplied))


def check_rate_limit(bucket_key: str, max_per_minute: int) -> tuple[bool, int]:
    now = time.time()
    window = 60.0
    dq = _rate_buckets[bucket_key]
    while dq and now - dq[0] > window:
        dq.popleft()
    if len(dq) >= max_per_minute:
        retry_after = max(1, int(window - (now - dq[0])))
        return False, retry_after
    dq.append(now)
    return True, 0


def reset_rate_limits() -> None:
    _rate_buckets.clear()


def get_current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    from sevasetu.models import User
    from sevasetu import db
    user = db.session.get(User, uid)
    if not user or not user.is_active:
        session.pop("user_id", None)
        return None
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("pages.login_page", next=request.path))
        return fn(*args, **kwargs)
    return wrapper


def role_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if not user:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required."}), 401
                return redirect(url_for("pages.login_page", next=request.path))
            if user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Forbidden: insufficient role permissions."}), 403
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def sanitize_filename(name: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", name or "document")
    clean = clean.lstrip(".")
    return clean[:120] or "document"


def safe_strip(val: Any, max_len: int = 1000) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    return s[:max_len]


def validate_magic_bytes(raw_bytes: bytes, ext: str) -> bool:
    """Verify uploaded file header matches declared extension."""
    if not raw_bytes or len(raw_bytes) < 8:
        return False
    ext = ext.lower()
    if ext == "pdf":
        return raw_bytes.startswith(b"%PDF-")
    if ext in ("jpg", "jpeg"):
        return raw_bytes.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    return False
