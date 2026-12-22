"""Service-configurable dynamic field, eligibility & banking validation engine."""
import re
from datetime import date, datetime


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MOBILE_IN_RE = re.compile(r"^[6-9]\d{9}$")
PIN_IN_RE = re.compile(r"^[1-9]\d{5}$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
BANK_ACC_RE = re.compile(r"^\d{9,18}$")


def mask_account_number(value: str | None) -> str:
    """Mask bank account number showing only last 4 digits."""
    if not value:
        return ""
    digits = re.sub(r"\s+", "", str(value))
    if len(digits) <= 4:
        return "*" * len(digits)
    return ("*" * (len(digits) - 4)) + digits[-4:]


def parse_date_flexible(raw: str | None) -> date | None:
    if not raw:
        return None
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%d %b %Y", "%d %B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def calculate_age(dob: date, ref: date | None = None) -> int:
    ref = ref or date.today()
    return ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))


def validate_application_fields(service, values: dict[str, str]) -> list[dict]:
    """Validate manual form values against the service's configured fields and rules."""
    findings: list[dict] = []
    field_map = {f.field_key: f for f in service.fields}

    # 1. Required & empty field checks
    for field in service.fields:
        raw = (values.get(field.field_key) or "").strip()
        if field.is_required and not raw:
            findings.append({
                "field_key": field.field_key,
                "canonical_key": field.canonical_key,
                "category": "banking" if field.field_key in ("account_number", "ifsc_code", "account_holder_name") else "field",
                "status": "missing",
                "severity": "critical" if field.field_key in ("full_name", "dob", "account_number", "ifsc_code") else "high",
                "title": f"Missing Required Field: {field.label}",
                "message": f"'{field.label}' is required for {service.name} but has not been entered.",
                "explanation": f"Public-service applications are frequently rejected or delayed when mandatory field '{field.label}' is blank.",
                "recommended_action": f"Enter your {field.label} accurately as shown on your official documents.",
                "evidence": {"label": field.label, "entered": ""},
            })
            continue

        if raw and field.field_type == "date":
            parsed = parse_date_flexible(raw)
            if not parsed:
                findings.append({
                    "field_key": field.field_key,
                    "canonical_key": field.canonical_key,
                    "category": "field",
                    "status": "invalid",
                    "severity": "critical",
                    "title": f"Invalid Date Format: {field.label}",
                    "message": f"'{raw}' is not a valid date.",
                    "explanation": "The entered date could not be parsed as a real calendar date.",
                    "recommended_action": "Use YYYY-MM-DD (or DD-MM-YYYY) format and check the day/month values.",
                    "evidence": {"label": field.label, "entered": raw},
                })
            elif parsed > date.today():
                findings.append({
                    "field_key": field.field_key,
                    "canonical_key": field.canonical_key,
                    "category": "field",
                    "status": "invalid",
                    "severity": "critical",
                    "title": f"Impossible Future Date: {field.label}",
                    "message": f"Date '{raw}' is in the future.",
                    "explanation": "A birth date or historical event date cannot be in the future.",
                    "recommended_action": "Check the year and re-enter the correct date.",
                    "evidence": {"label": field.label, "entered": raw},
                })
            else:
                findings.append({
                    "field_key": field.field_key,
                    "canonical_key": field.canonical_key,
                    "category": "field",
                    "status": "valid",
                    "severity": "info",
                    "title": f"Valid Field: {field.label}",
                    "message": f"'{field.label}' is present and uses a valid calendar date.",
                    "explanation": "Validated by deterministic date format check.",
                    "recommended_action": "No action needed unless it differs from your supporting documents.",
                    "evidence": {"label": field.label, "entered": raw},
                })
        elif raw:
            # Tentative valid unless a rule below flags it
            pass

    # Track keys flagged by rules so we can emit 'valid' for clean ones
    flagged_keys = {f["field_key"] for f in findings}

    # 2. Configurable validation rules
    for rule in service.rules:
        if not rule.is_active:
            continue
        fk = rule.field_key
        field = field_map.get(fk)
        label = field.label if field else fk
        canonical = field.canonical_key if field else None
        raw = (values.get(fk) or "").strip()
        if not raw:
            continue
        params = rule.rule_params_json or {}
        cat = "banking" if rule.rule_type in ("ifsc", "bank_account") else ("eligibility" if rule.rule_type in ("age_range", "numeric_range") else "field")

        passed = True
        extra_msg = ""

        if rule.rule_type == "email":
            passed = bool(EMAIL_RE.match(raw))
        elif rule.rule_type == "mobile_in":
            cleaned = re.sub(r"[\s\-+]", "", raw)
            if cleaned.startswith("91") and len(cleaned) == 12:
                cleaned = cleaned[2:]
            passed = bool(MOBILE_IN_RE.match(cleaned))
        elif rule.rule_type == "pin_code":
            passed = bool(PIN_IN_RE.match(re.sub(r"\s+", "", raw)))
        elif rule.rule_type == "ifsc":
            passed = bool(IFSC_RE.match(raw.upper().replace(" ", "")))
            if passed:
                extra_msg = " Format valid only — live bank/IFSC API verification is unavailable."
        elif rule.rule_type == "bank_account":
            cleaned = re.sub(r"[\s\-]", "", raw)
            passed = bool(BANK_ACC_RE.match(cleaned))
            if passed:
                extra_msg = " Format valid only — account existence requires an authorized banking API."
        elif rule.rule_type == "age_range":
            dob = parse_date_flexible(raw)
            if not dob:
                continue  # already flagged
            age = calculate_age(dob)
            min_age = params.get("min_age", 0)
            max_age = params.get("max_age", 150)
            passed = min_age <= age <= max_age
            if not passed:
                extra_msg = f" Calculated age is {age} years (expected {min_age}–{max_age})."
        elif rule.rule_type == "numeric_range":
            try:
                num = float(raw.replace(",", ""))
                min_v = params.get("min")
                max_v = params.get("max")
                if min_v is not None and num < float(min_v):
                    passed = False
                if max_v is not None and num > float(max_v):
                    passed = False
            except ValueError:
                passed = False
                extra_msg = " Value is not a valid number."
        elif rule.rule_type == "regex":
            pattern = params.get("pattern", "")
            if pattern:
                passed = bool(re.match(pattern, raw))

        display_val = mask_account_number(raw) if fk == "account_number" else raw
        if not passed:
            flagged_keys.add(fk)
            findings.append({
                "field_key": fk,
                "canonical_key": canonical,
                "category": cat,
                "status": "invalid",
                "severity": rule.severity,
                "title": f"Validation Failed: {label}",
                "message": f"{rule.error_message}{extra_msg}",
                "explanation": rule.explanation or "The entered value did not satisfy the configured validation rule.",
                "recommended_action": f"Correct '{label}' and revalidate your application.",
                "evidence": {"label": label, "entered": display_val, "rule_type": rule.rule_type},
            })
        elif rule.rule_type in ("ifsc", "bank_account"):
            flagged_keys.add(fk)
            findings.append({
                "field_key": fk,
                "canonical_key": canonical,
                "category": "banking",
                "status": "valid",
                "severity": "info",
                "title": f"Format Valid: {label}",
                "message": f"'{label}' ({display_val}) passes format validation.{extra_msg}",
                "explanation": "Syntax check passed. External banking verification is not connected in this deployment.",
                "recommended_action": "Ensure a bank passbook or statement is uploaded for document comparison.",
                "evidence": {"label": label, "entered": display_val, "external_status": "External Verification Unavailable"},
            })

    # 3. Mark remaining populated fields as format-valid
    for field in service.fields:
        raw = (values.get(field.field_key) or "").strip()
        if raw and field.field_key not in flagged_keys:
            display_val = mask_account_number(raw) if field.is_sensitive else raw
            findings.append({
                "field_key": field.field_key,
                "canonical_key": field.canonical_key,
                "category": "field",
                "status": "valid",
                "severity": "info",
                "title": f"Valid Field: {field.label}",
                "message": f"'{field.label}' is populated and passed format checks.",
                "explanation": "Validated by service field rules.",
                "recommended_action": "No action required.",
                "evidence": {"label": field.label, "entered": display_val},
            })

    return findings
