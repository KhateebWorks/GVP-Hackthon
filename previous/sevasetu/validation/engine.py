"""SevaSetu AI - Hybrid Application Validation Engine.

Combines:
1. Rule-based validation (configurable DB rules per service or global)
2. Format validation (email, phone, dates, PIN, IFSC, account numbers)
3. Missing field & required document checks
4. Cross-field comparison (e.g., DOB vs age sanity, account confirmation, bank name vs IFSC)
5. Cross-document OCR comparison (name, DOB, income, IFSC, account number)
6. Data-entry error & anomaly detection (typos, duplicate chars, repeated digits, outliers)
7. Document validation (corrupted, unreadable, duplicate hash, expiry date)
8. Duplicate application detection (never auto-rejects)
9. Explainable Application Readiness Score (NOT official approval or eligibility)
"""
import json
import re
from datetime import date, datetime
from typing import Optional

from sevasetu import db
from sevasetu.banking.validator import validate_banking_details
from sevasetu.models import (
    Application,
    ValidationIssue,
    ValidationRule,
    ValidationRun,
)
from sevasetu.security import decrypt_value, mask_account_number
from sevasetu.validation.duplicate_detector import find_duplicate_applications
from sevasetu.validation.fuzzy import (
    compare_names,
    detect_income_outlier,
    detect_keyboard_or_name_typos,
    detect_repeated_digit_anomaly,
)


def _issue_dict(
    *,
    field_name: str,
    entered_value: Optional[str],
    category: str,
    severity: str,
    detection_method: str,
    rule_code: str,
    certainty_label: str,
    explanation_en: str,
    suggestion_en: str,
    extracted_value: Optional[str] = None,
    confidence: Optional[float] = None,
    explanation_hi: Optional[str] = None,
    explanation_te: Optional[str] = None,
    suggestion_hi: Optional[str] = None,
    suggestion_te: Optional[str] = None,
) -> dict:
    return {
        "issue_key": f"{rule_code}:{field_name}",
        "field_name": field_name,
        "entered_value": "" if entered_value is None else str(entered_value),
        "extracted_value": None if extracted_value is None else str(extracted_value),
        "category": category,
        "severity": severity,
        "detection_method": detection_method,
        "rule_code": rule_code,
        "certainty_label": certainty_label,
        "confidence": confidence,
        "explanation_en": explanation_en,
        "explanation_hi": explanation_hi or explanation_en,
        "explanation_te": explanation_te or explanation_en,
        "suggestion_en": suggestion_en,
        "suggestion_hi": suggestion_hi or suggestion_en,
        "suggestion_te": suggestion_te or suggestion_en,
    }


def _evaluate_rule(rule: ValidationRule, form_data: dict) -> Optional[dict]:
    val = form_data.get(rule.field_name)
    sval = "" if val is None else str(val).strip()
    if not sval:
        return None  # Missing values are handled by mandatory-field checks
    params = rule.params()

    if rule.rule_type == "regex":
        pattern = params.get("pattern", "")
        if pattern and not re.match(pattern, sval):
            return _issue_dict(
                field_name=rule.field_name,
                entered_value=sval,
                category=rule.category,
                severity=rule.severity,
                detection_method="rule_based",
                rule_code=rule.rule_code,
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=rule.message_en,
                explanation_hi=rule.message_hi,
                explanation_te=rule.message_te,
                suggestion_en=rule.suggestion_en or "",
                suggestion_hi=rule.suggestion_hi,
                suggestion_te=rule.suggestion_te,
            )

    elif rule.rule_type == "date_format":
        fmt = params.get("format", "%Y-%m-%d")
        try:
            dt = datetime.strptime(sval, fmt).date()
            if dt > date.today():
                return _issue_dict(
                    field_name=rule.field_name,
                    entered_value=sval,
                    category="data_entry",
                    severity="error",
                    detection_method="rule_based",
                    rule_code=f"{rule.rule_code}_FUTURE",
                    certainty_label="confirmed_format_error",
                    confidence=1.0,
                    explanation_en="Date of birth cannot be in the future.",
                    explanation_hi="जन्म तिथि भविष्य में नहीं हो सकती।",
                    explanation_te="పుట్టిన తేదీ భవిష్యత్తులో ఉండకూడదు.",
                    suggestion_en="Verify the year entered in Date of Birth.",
                    suggestion_hi="जन्म तिथि का वर्ष दोबारा जाँचें।",
                    suggestion_te="పుట్టిన తేదీలోని సంవత్సరాన్ని సరిచూడండి.",
                )
        except ValueError:
            # Try suggesting ISO format if DD/MM/YYYY was typed
            suggested = "Use YYYY-MM-DD (e.g., 2004-06-15)."
            m = re.match(r"^(\d{2})[/\-](\d{2})[/\-](\d{4})$", sval)
            if m:
                d, mo, yr = m.groups()
                suggested = f"{yr}-{mo}-{d}"
            return _issue_dict(
                field_name=rule.field_name,
                entered_value=sval,
                category=rule.category,
                severity=rule.severity,
                detection_method="rule_based",
                rule_code=rule.rule_code,
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=rule.message_en,
                explanation_hi=rule.message_hi,
                explanation_te=rule.message_te,
                suggestion_en=suggested if re.match(r"^\d{4}-\d{2}-\d{2}$", suggested) else (rule.suggestion_en or suggested),
                suggestion_hi=suggested if re.match(r"^\d{4}-\d{2}-\d{2}$", suggested) else (rule.suggestion_hi or suggested),
                suggestion_te=suggested if re.match(r"^\d{4}-\d{2}-\d{2}$", suggested) else (rule.suggestion_te or suggested),
            )

    elif rule.rule_type == "range":
        try:
            num = float(re.sub(r"[^0-9.\-]", "", sval))
        except ValueError:
            return _issue_dict(
                field_name=rule.field_name,
                entered_value=sval,
                category="format",
                severity="error",
                detection_method="rule_based",
                rule_code=rule.rule_code,
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=f"Field '{rule.field_name}' must contain a valid numeric value.",
                suggestion_en="Remove currency symbols or letters and enter numbers only.",
            )
        lo, hi = params.get("min"), params.get("max")
        if (lo is not None and num < float(lo)) or (hi is not None and num > float(hi)):
            return _issue_dict(
                field_name=rule.field_name,
                entered_value=sval,
                category=rule.category,
                severity=rule.severity,
                detection_method="rule_based",
                rule_code=rule.rule_code,
                certainty_label="uncertain_ai",
                confidence=0.80,
                explanation_en=rule.message_en,
                explanation_hi=rule.message_hi,
                explanation_te=rule.message_te,
                suggestion_en=rule.suggestion_en or "Verify the numeric value.",
                suggestion_hi=rule.suggestion_hi,
                suggestion_te=rule.suggestion_te,
            )

    elif rule.rule_type == "custom_min_len":
        min_len = int(params.get("min_len", 5))
        if len(sval) < min_len:
            return _issue_dict(
                field_name=rule.field_name,
                entered_value=sval,
                category=rule.category,
                severity=rule.severity,
                detection_method="rule_based",
                rule_code=rule.rule_code,
                certainty_label="potential_inconsistency",
                confidence=0.85,
                explanation_en=rule.message_en,
                explanation_hi=rule.message_hi,
                explanation_te=rule.message_te,
                suggestion_en=rule.suggestion_en or f"Provide at least {min_len} characters.",
            )

    elif rule.rule_type == "max_len":
        max_len = int(params.get("max_len", 200))
        if len(sval) > max_len:
            return _issue_dict(
                field_name=rule.field_name,
                entered_value=sval,
                category=rule.category,
                severity=rule.severity,
                detection_method="rule_based",
                rule_code=rule.rule_code,
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=rule.message_en,
                suggestion_en=rule.suggestion_en or f"Shorten to at most {max_len} characters.",
            )

    return None


def evaluate_payload_against_rules(service, form_data: dict, extra_rules: Optional[list] = None) -> list[dict]:
    """Pure evaluation helper used by BOTH the main validator AND the Admin Rule Simulator."""
    issues = []
    # 1. Missing mandatory fields
    for field in service.fields_schema():
        if field.get("required"):
            val = form_data.get(field["name"])
            if val is None or str(val).strip() == "":
                issues.append(_issue_dict(
                    field_name=field["name"],
                    entered_value="",
                    category="missing",
                    severity="error",
                    detection_method="rule_based",
                    rule_code=f"REQ_{field['name'].upper()}",
                    certainty_label="confirmed_format_error",
                    confidence=1.0,
                    explanation_en=f"Mandatory field '{field.get('label_en', field['name'])}' is missing.",
                    explanation_hi=f"अनिवार्य फ़ील्ड '{field.get('label_hi', field['name'])}' खाली है।",
                    explanation_te=f"తప్పనిసరి ఫీల్డ్ '{field.get('label_te', field['name'])}' ఖాళీగా ఉంది.",
                    suggestion_en=f"Please enter {field.get('label_en', field['name'])}.",
                    suggestion_hi=f"कृपया {field.get('label_hi', field['name'])} दर्ज करें।",
                    suggestion_te=f"దయచేసి {field.get('label_te', field['name'])} నమోదు చేయండి.",
                ))

    # 2. Active DB rules (global + service-specific) + optional simulation rule(s)
    rules = ValidationRule.query.filter(
        ValidationRule.is_active.is_(True),
        db.or_(ValidationRule.service_id.is_(None), ValidationRule.service_id == service.id),
    ).all()
    if extra_rules:
        rules = list(rules) + list(extra_rules)

    for rule in rules:
        hit = _evaluate_rule(rule, form_data)
        if hit:
            issues.append(hit)

    # 3. AI-assisted data-entry typo & anomaly checks
    full_name = str(form_data.get("full_name") or "").strip()
    if full_name:
        typos = detect_keyboard_or_name_typos(full_name)
        if "contains_digits" in typos:
            issues.append(_issue_dict(
                field_name="full_name",
                entered_value=full_name,
                category="data_entry",
                severity="error",
                detection_method="ai_pattern_check",
                rule_code="AI_NAME_DIGITS",
                certainty_label="confirmed_format_error",
                confidence=0.98,
                explanation_en="Applicant name contains numeric digits, which usually indicates a typing error.",
                explanation_hi="आवेदक के नाम में अंक हैं, जो संभवतः टाइपिंग त्रुटि है।",
                explanation_te="దరఖాస్తుదారు పేరులో అంకెలు ఉన్నాయి; ఇది టైపింగ్ పొరపాటు కావచ్చు.",
                suggestion_en=re.sub(r"\d+", "", full_name).strip(),
            ))
        if "repeated_characters" in typos:
            issues.append(_issue_dict(
                field_name="full_name",
                entered_value=full_name,
                category="data_entry",
                severity="warning",
                detection_method="ai_pattern_check",
                rule_code="AI_NAME_REPEAT_CHARS",
                certainty_label="uncertain_ai",
                confidence=0.78,
                explanation_en="Repeated consecutive letters detected in name — possible accidental key hold or spelling mistake.",
                explanation_hi="नाम में लगातार दोहराए गए अक्षर मिले — संभवतः टाइपिंग गलती।",
                explanation_te="పేరులో వరుసగా పునరావృతమైన అక్షరాలు గుర్తించబడ్డాయి.",
                suggestion_en=re.sub(r"([a-zA-Z])\1{2,}", r"\1\1", full_name),
            ))
        if "duplicate_word" in typos:
            issues.append(_issue_dict(
                field_name="full_name",
                entered_value=full_name,
                category="data_entry",
                severity="warning",
                detection_method="ai_pattern_check",
                rule_code="AI_NAME_DUP_WORD",
                certainty_label="uncertain_ai",
                confidence=0.80,
                explanation_en="Duplicate consecutive word found in applicant name.",
                suggestion_en=re.sub(r"\b([A-Za-z]{2,})\s+\1\b", r"\1", full_name, flags=re.IGNORECASE),
            ))

    # Repeated digits in phone
    phone = str(form_data.get("phone") or "").strip()
    if phone and re.match(r"^[6-9]\d{9}$", phone) and detect_repeated_digit_anomaly(phone, min_run=6):
        issues.append(_issue_dict(
            field_name="phone",
            entered_value=phone,
            category="anomaly",
            severity="warning",
            detection_method="statistical_anomaly",
            rule_code="ANOM_PHONE_REPEATED",
            certainty_label="uncertain_ai",
            confidence=0.74,
            explanation_en="Mobile number contains an unusually long sequence of repeated or sequential digits.",
            explanation_hi="मोबाइल नंबर में लगातार समान या क्रमिक अंक दिखाई दे रहे हैं।",
            explanation_te="మొబైల్ నంబర్‌లో అసాధారణంగా పునరావృతమయ్యే అంకెలు ఉన్నాయి.",
            suggestion_en="Confirm this is your active personal mobile number.",
        ))

    # Income statistical anomaly check
    raw_income = str(form_data.get("annual_income") or "").strip()
    if raw_income:
        try:
            inc = float(re.sub(r"[^0-9.\-]", "", raw_income))
            outlier = detect_income_outlier(inc, service.code)
            if outlier:
                issues.append(_issue_dict(
                    field_name="annual_income",
                    entered_value=raw_income,
                    category="anomaly",
                    severity="error" if outlier["type"] == "negative_income" else "warning",
                    detection_method="statistical_anomaly",
                    rule_code=f"ANOM_{outlier['type'].upper()}",
                    certainty_label="uncertain_ai",
                    confidence=outlier["confidence"],
                    explanation_en=outlier["reason"],
                    suggestion_en="Double-check whether annual income was entered correctly with the right number of digits.",
                ))
        except ValueError:
            pass

    # Cross-field check: parent name identical to applicant name
    father_name = str(form_data.get("father_name") or "").strip()
    if full_name and father_name and full_name.lower() == father_name.lower():
        issues.append(_issue_dict(
            field_name="father_name",
            entered_value=father_name,
            category="inconsistency",
            severity="warning",
            detection_method="cross_field",
            rule_code="XFLD_SAME_APPLICANT_PARENT_NAME",
            certainty_label="potential_inconsistency",
            confidence=0.82,
            explanation_en="Applicant name and parent/guardian name are identical. Please verify you didn't copy the same name twice.",
            explanation_hi="आवेदक और अभिभावक का नाम बिल्कुल समान है। कृपया जाँच लें।",
            explanation_te="దరఖాస్తుదారు మరియు సంరక్షకుల పేరు ఒకేలా ఉంది. దయచేసి సరిచూడండి.",
            suggestion_en="Confirm your parent/guardian's full legal name.",
        ))

    return issues


def run_validation(application: Application, triggered_by=None, *, commit: bool = True) -> ValidationRun:
    """Execute full hybrid validation pipeline and persist ValidationRun + ValidationIssue rows."""
    service = application.service
    form_data = application.form_data()
    docs = list(application.documents)

    all_issues = evaluate_payload_against_rules(service, form_data)

    # 4. Document completeness, readability, corruption, duplicate, expiry checks
    req_docs = service.required_docs()
    uploaded_by_type = {}
    for d in docs:
        uploaded_by_type.setdefault(d.doc_type, []).append(d)

    for rd in req_docs:
        dtype = rd["doc_type"]
        if rd.get("required") and dtype not in uploaded_by_type:
            all_issues.append(_issue_dict(
                field_name=f"document:{dtype}",
                entered_value="",
                category="document",
                severity="error",
                detection_method="document_intelligence",
                rule_code=f"DOC_MISSING_{dtype.upper()}",
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=f"Required document '{rd.get('label_en', dtype)}' has not been uploaded.",
                explanation_hi=f"आवश्यक दस्तावेज़ '{rd.get('label_hi', dtype)}' अपलोड नहीं किया गया है।",
                explanation_te=f"అవసరమైన పత్రం '{rd.get('label_te', dtype)}' అప్‌లోడ్ చేయబడలేదు.",
                suggestion_en="Upload a clear PDF, JPG, JPEG, or PNG copy of this document.",
                suggestion_hi="इस दस्तावेज़ की स्पष्ट PDF, JPG या PNG प्रति अपलोड करें।",
                suggestion_te="ఈ పత్రం యొక్క స్పష్టమైన PDF, JPG లేదా PNG ప్రతిని అప్‌లోడ్ చేయండి.",
            ))

    ocr_bank_fields = {}
    for d in docs:
        effective_fields = d.extracted_fields()
        effective_fields.update(d.confirmed_fields() or {})

        if not d.is_valid_format:
            all_issues.append(_issue_dict(
                field_name=f"document:{d.doc_type}",
                entered_value=d.original_filename,
                category="document",
                severity="critical",
                detection_method="document_intelligence",
                rule_code="DOC_INVALID_FORMAT",
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=f"Uploaded file '{d.original_filename}' has an invalid or unsupported format.",
                suggestion_en="Replace with a valid PDF, JPG, JPEG, or PNG file.",
            ))
        if d.ocr_status == "corrupted":
            all_issues.append(_issue_dict(
                field_name=f"document:{d.doc_type}",
                entered_value=d.original_filename,
                category="document",
                severity="critical",
                detection_method="document_intelligence",
                rule_code="DOC_CORRUPTED",
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en=f"File '{d.original_filename}' appears corrupted and could not be parsed.",
                suggestion_en="Re-export or re-scan the document and upload again.",
            ))
        elif not d.is_readable:
            all_issues.append(_issue_dict(
                field_name=f"document:{d.doc_type}",
                entered_value=f"Readability {d.readability_score}%",
                category="document",
                severity="warning",
                detection_method="ocr_readability",
                rule_code="DOC_LOW_READABILITY",
                certainty_label="uncertain_ai",
                confidence=0.80,
                explanation_en=f"Document '{d.original_filename}' may be unreadable or missing extractable text (readability {d.readability_score}%).",
                explanation_hi=f"दस्तावेज़ '{d.original_filename}' अस्पष्ट है या पाठ पढ़ा नहीं जा सका।",
                explanation_te=f"పత్రం '{d.original_filename}' చదవడానికి స్పష్టంగా లేదు.",
                suggestion_en="Upload a sharper scan or text-searchable PDF, or confirm extracted fields manually.",
            ))
        if d.is_duplicate:
            all_issues.append(_issue_dict(
                field_name=f"document:{d.doc_type}",
                entered_value=d.original_filename,
                category="document",
                severity="warning",
                detection_method="document_intelligence",
                rule_code="DOC_DUPLICATE_HASH",
                certainty_label="potential_inconsistency",
                confidence=0.95,
                explanation_en=f"File '{d.original_filename}' is identical (SHA-256 match) to another uploaded document.",
                suggestion_en="Confirm you uploaded the intended distinct supporting document.",
            ))
        if d.is_expired and d.expiry_date:
            all_issues.append(_issue_dict(
                field_name=f"document:{d.doc_type}",
                entered_value=d.expiry_date.isoformat(),
                category="document",
                severity="warning",
                detection_method="document_intelligence",
                rule_code="DOC_EXPIRED",
                certainty_label="potential_inconsistency",
                confidence=0.92,
                explanation_en=f"Document '{d.original_filename}' shows validity ending {d.expiry_date.isoformat()}, which is in the past.",
                explanation_hi=f"दस्तावेज़ '{d.original_filename}' की वैधता तिथि {d.expiry_date.isoformat()} समाप्त हो चुकी है।",
                explanation_te=f"పత్రం '{d.original_filename}' గడువు తేదీ {d.expiry_date.isoformat()} ముగిసింది.",
                suggestion_en="Upload a renewed/current document if required by the issuing authority.",
            ))

        # 5. Cross-document comparison (OCR fields vs form fields)
        app_name = str(form_data.get("full_name") or "").strip()
        if effective_fields.get("full_name") and app_name:
            cmp = compare_names(app_name, effective_fields["full_name"])
            if cmp["match"] != "exact":
                sev = "warning" if cmp["score"] >= 0.72 else "error"
                all_issues.append(_issue_dict(
                    field_name="full_name",
                    entered_value=app_name,
                    extracted_value=effective_fields["full_name"],
                    category="inconsistency",
                    severity=sev,
                    detection_method="cross_document_ocr",
                    rule_code=f"XDOC_NAME_{d.doc_type.upper()}",
                    certainty_label="potential_inconsistency",
                    confidence=cmp["score"],
                    explanation_en=(
                        f"Applicant name '{app_name}' differs from name '{effective_fields['full_name']}' "
                        f"extracted from {d.doc_type.replace('_', ' ')} ({d.original_filename}). "
                        f"{cmp['reason']} Flagged for review — not treated as fraud."
                    ),
                    explanation_hi=(
                        f"आवेदन में नाम '{app_name}' और दस्तावेज़ ({d.original_filename}) में नाम "
                        f"'{effective_fields['full_name']}' भिन्न हैं। समीक्षा हेतु चिह्नित किया गया है।"
                    ),
                    explanation_te=(
                        f"దరఖాస్తు పేరు '{app_name}' మరియు పత్రం ({d.original_filename}) లోని పేరు "
                        f"'{effective_fields['full_name']}' భిన్నంగా ఉన్నాయి. సమీక్ష కోసం గుర్తించబడింది."
                    ),
                    suggestion_en=effective_fields["full_name"],
                ))

        app_dob = str(form_data.get("date_of_birth") or "").strip()
        if effective_fields.get("date_of_birth") and app_dob and effective_fields["date_of_birth"] != app_dob:
            all_issues.append(_issue_dict(
                field_name="date_of_birth",
                entered_value=app_dob,
                extracted_value=effective_fields["date_of_birth"],
                category="inconsistency",
                severity="error",
                detection_method="cross_document_ocr",
                rule_code=f"XDOC_DOB_{d.doc_type.upper()}",
                certainty_label="potential_inconsistency",
                confidence=0.90,
                explanation_en=(
                    f"Entered DOB '{app_dob}' does not match DOB '{effective_fields['date_of_birth']}' "
                    f"extracted from {d.original_filename}."
                ),
                explanation_hi=f"दर्ज जन्म तिथि '{app_dob}' दस्तावेज़ की तिथि '{effective_fields['date_of_birth']}' से मेल नहीं खाती।",
                explanation_te=f"పుట్టిన తేదీ '{app_dob}' పత్రంలోని తేదీ '{effective_fields['date_of_birth']}' తో సరిపోలలేదు.",
                suggestion_en=effective_fields["date_of_birth"],
            ))

        app_inc = str(form_data.get("annual_income") or "").strip()
        if effective_fields.get("annual_income") and app_inc:
            try:
                f_app = float(re.sub(r"[^0-9.]", "", app_inc))
                f_doc = float(re.sub(r"[^0-9.]", "", effective_fields["annual_income"]))
                if abs(f_app - f_doc) > 1.0:
                    all_issues.append(_issue_dict(
                        field_name="annual_income",
                        entered_value=app_inc,
                        extracted_value=effective_fields["annual_income"],
                        category="inconsistency",
                        severity="warning",
                        detection_method="cross_document_ocr",
                        rule_code=f"XDOC_INCOME_{d.doc_type.upper()}",
                        certainty_label="potential_inconsistency",
                        confidence=0.88,
                        explanation_en=(
                            f"Declared annual income (₹{int(f_app):,}) differs from income extracted from "
                            f"{d.original_filename} (₹{int(f_doc):,})."
                        ),
                        suggestion_en=str(int(f_doc)),
                    ))
            except ValueError:
                pass

        if d.doc_type == "bank_passbook" or d.detected_doc_class == "bank_passbook":
            ocr_bank_fields.update(effective_fields)

    # 6. Banking validation (only for services that require banking)
    banking_summary = {"required": service.requires_banking, "status": "Not Required"}
    if service.requires_banking:
        brec = application.banking
        if brec:
            plain_acc = decrypt_value(brec.account_number_encrypted) or ""
            b_res = validate_banking_details(
                account_holder_name=brec.account_holder_name or "",
                applicant_name=str(form_data.get("full_name") or ""),
                bank_name=brec.bank_name or "",
                branch_name=brec.branch_name or "",
                account_number=plain_acc,
                confirm_account_number=plain_acc if brec.confirm_matched else "",
                ifsc_code=brec.ifsc_code or "",
                account_type=brec.account_type or "",
                ocr_bank_fields=ocr_bank_fields,
                has_existing_encrypted_account=bool(brec.account_number_encrypted),
            )
            brec.basic_format_status = b_res["basic_format_status"]
            brec.name_match_score = b_res["name_match_score"]
            brec.name_match_status = b_res["name_match_status"]
            # Preserve real provider verification status if already verified by authorised provider
            if brec.verification_status not in ("Verified by Authorised Provider",):
                brec.verification_status = b_res["recommended_status"]
            banking_summary = {
                "required": True,
                "basic_format_status": b_res["basic_format_status"],
                "verification_status": brec.verification_status,
                "masked_account": brec.account_number_masked or mask_account_number(plain_acc),
                "is_simulated_mode": brec.is_simulated_mode,
            }
            for bi in b_res["issues"]:
                bi["issue_key"] = f"{bi['rule_code']}:{bi['field_name']}"
                all_issues.append(bi)
        else:
            all_issues.append(_issue_dict(
                field_name="banking_details",
                entered_value="",
                category="missing",
                severity="error",
                detection_method="banking_validation",
                rule_code="BANK_DETAILS_MISSING",
                certainty_label="confirmed_format_error",
                confidence=1.0,
                explanation_en="Banking details are required for this service but have not been provided yet.",
                explanation_hi="इस सेवा के लिए बैंकिंग विवरण आवश्यक हैं।",
                explanation_te="ఈ సేవకు బ్యాంకింగ్ వివరాలు అవసరం.",
                suggestion_en="Open the Banking Validation step and enter account details.",
            ))
            banking_summary = {"required": True, "status": "Not Started"}

    # 7. Duplicate application detection (warning only — NEVER auto-rejects)
    dup_matches = find_duplicate_applications(application)
    application.duplicate_flag = len(dup_matches) > 0
    application.duplicate_matches_json = json.dumps(dup_matches)
    if dup_matches:
        top = dup_matches[0]
        all_issues.append(_issue_dict(
            field_name="application",
            entered_value=application.reference_no,
            extracted_value=top["reference_no"],
            category="anomaly",
            severity="info" if top["match_type"] == "potential_similar" else "warning",
            detection_method="duplicate_detection",
            rule_code="DUP_APPLICATION_MATCH",
            certainty_label="potential_inconsistency",
            confidence=top["similarity_score"],
            explanation_en=(
                f"Potential similar application detected: {top['reference_no']} "
                f"(similarity {int(top['similarity_score'] * 100)}%, reasons: {', '.join(top['reasons'])}). "
                "Flagged for review — NOT automatically rejected."
            ),
            suggestion_en="Check My Applications to avoid submitting a duplicate request.",
        ))

    # 8. Compute explainable Readiness Score (0-100)
    req_fields = [f for f in service.fields_schema() if f.get("required")]
    filled_req = sum(1 for f in req_fields if str(form_data.get(f["name"]) or "").strip() != "")
    completeness_pct = (filled_req / len(req_fields) * 100.0) if req_fields else 100.0

    req_doc_defs = [d for d in service.required_docs() if d.get("required")]
    present_req_docs = sum(1 for d in req_doc_defs if d["doc_type"] in uploaded_by_type)
    doc_avail_pct = (present_req_docs / len(req_doc_defs) * 100.0) if req_doc_defs else 100.0

    if docs:
        doc_read_pct = sum(float(d.readability_score or 0.0) for d in docs) / len(docs)
    else:
        doc_read_pct = 0.0 if req_doc_defs else 100.0

    consistency_issues = [i for i in all_issues if i["category"] == "inconsistency"]
    consistency_pct = max(0.0, 100.0 - len(consistency_issues) * 22.0)

    fmt_issues = [i for i in all_issues if i["severity"] in ("critical", "error") and i["category"] in ("format", "data_entry", "missing", "document")]
    validation_pct = max(0.0, 100.0 - len(fmt_issues) * 18.0)

    readiness_score = round(
        completeness_pct * 0.25
        + doc_avail_pct * 0.20
        + doc_read_pct * 0.15
        + consistency_pct * 0.20
        + validation_pct * 0.20,
        1,
    )
    breakdown = {
        "completeness": round(completeness_pct, 1),
        "document_availability": round(doc_avail_pct, 1),
        "document_readability": round(doc_read_pct, 1),
        "information_consistency": round(consistency_pct, 1),
        "required_validations": round(validation_pct, 1),
        "disclaimer": "Readiness reflects pre-submission validation checks only — NOT official approval or eligibility.",
    }

    existing_runs = ValidationRun.query.filter_by(application_id=application.id).order_by(ValidationRun.run_number.asc()).all()
    run_number = (existing_runs[-1].run_number + 1) if existing_runs else 1
    initial_total = existing_runs[0].total_issues if existing_runs else len(all_issues)

    # Carry forward explicit "rejected" (Keep Original) acknowledgements when the entered value hasn't changed
    kept_original_map = {}
    if existing_runs:
        for prev_iss in existing_runs[-1].issues:
            if prev_iss.resolution_status == "rejected":
                kept_original_map[(prev_iss.issue_key, prev_iss.entered_value or "")] = prev_iss.applicant_confirmed_value

    open_issues_count = 0
    crit_c = err_c = warn_c = info_c = 0
    for iss in all_issues:
        is_kept = (iss["issue_key"], iss["entered_value"] or "") in kept_original_map and iss["severity"] in ("warning", "info")
        iss["_resolution_status"] = "rejected" if is_kept else "open"
        iss["_confirmed_value"] = kept_original_map.get((iss["issue_key"], iss["entered_value"] or "")) if is_kept else None
        if not is_kept:
            open_issues_count += 1
            if iss["severity"] == "critical":
                crit_c += 1
            elif iss["severity"] == "error":
                err_c += 1
            elif iss["severity"] == "warning":
                warn_c += 1
            elif iss["severity"] == "info":
                info_c += 1

    resolved_since_initial = max(0, initial_total - open_issues_count)

    run = ValidationRun(
        application_id=application.id,
        run_number=run_number,
        triggered_by=triggered_by.id if triggered_by else None,
        readiness_score=readiness_score,
        breakdown_json=json.dumps(breakdown),
        total_issues=open_issues_count,
        critical_count=crit_c,
        error_count=err_c,
        warning_count=warn_c,
        info_count=info_c,
        resolved_since_initial=resolved_since_initial,
        summary_json=json.dumps({
            "banking": banking_summary,
            "duplicate_matches_count": len(dup_matches),
            "initial_issue_count": initial_total,
            "remaining_issues": open_issues_count,
        }),
    )
    db.session.add(run)
    db.session.flush()

    for iss in all_issues:
        db.session.add(ValidationIssue(
            run_id=run.id,
            application_id=application.id,
            issue_key=iss["issue_key"],
            field_name=iss["field_name"],
            entered_value=iss["entered_value"],
            extracted_value=iss.get("extracted_value"),
            category=iss["category"],
            severity=iss["severity"],
            detection_method=iss["detection_method"],
            rule_code=iss["rule_code"],
            certainty_label=iss["certainty_label"],
            confidence=iss.get("confidence"),
            explanation_en=iss["explanation_en"],
            explanation_hi=iss.get("explanation_hi"),
            explanation_te=iss.get("explanation_te"),
            suggestion_en=iss.get("suggestion_en"),
            suggestion_hi=iss.get("suggestion_hi"),
            suggestion_te=iss.get("suggestion_te"),
            resolution_status=iss["_resolution_status"],
            applicant_confirmed_value=iss["_confirmed_value"],
        ))

    if application.initial_issue_count is None:
        application.initial_issue_count = open_issues_count
    application.latest_issue_count = open_issues_count
    application.readiness_score = readiness_score
    application.readiness_breakdown_json = json.dumps(breakdown)

    if application.status in ("draft", "needs_correction", "validated_ready"):
        if crit_c + err_c > 0:
            application.status = "needs_correction"
        else:
            application.status = "validated_ready"

    if commit:
        db.session.commit()
    return run
