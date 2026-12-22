"""Dedicated Banking Information Validation Module.

Clearly separates:
1. Basic format validation (syntax, confirm-match, IFSC lookup)
2. Cross-document consistency (passbook OCR vs entered details)
3. Account-holder name matching against applicant name
4. External authorised provider verification (handled in provider.py)

NEVER collects or stores ATM PINs, UPI PINs, CVVs, OTPs, or internet banking passwords.
"""
import re
from typing import Optional
from sevasetu.models import BankIfscReference
from sevasetu.security import mask_account_number
from sevasetu.validation.fuzzy import compare_names

IFSC_REGEX = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
ACCOUNT_REGEX = re.compile(r"^\d{9,18}$")


def lookup_ifsc(ifsc_code: str) -> Optional[BankIfscReference]:
    if not ifsc_code:
        return None
    return BankIfscReference.query.filter_by(ifsc_code=ifsc_code.strip().upper()).first()


def validate_banking_details(
    *,
    account_holder_name: str,
    applicant_name: str,
    bank_name: str,
    branch_name: str,
    account_number: str,
    confirm_account_number: str,
    ifsc_code: str,
    account_type: str,
    ocr_bank_fields: Optional[dict] = None,
    has_existing_encrypted_account: bool = False,
) -> dict:
    issues = []
    ocr_bank_fields = ocr_bank_fields or {}

    holder = (account_holder_name or "").strip()
    bank = (bank_name or "").strip()
    branch = (branch_name or "").strip()
    acc = re.sub(r"\s+", "", account_number or "")
    acc_confirm = re.sub(r"\s+", "", confirm_account_number or "")
    ifsc = (ifsc_code or "").strip().upper()
    acc_type = (account_type or "").strip()

    # Mandatory banking fields
    if not holder:
        issues.append(_bank_issue("BANK_MISSING_HOLDER", "account_holder_name", "", "missing", "error",
                                  "Account holder name is required.",
                                  "Enter the exact name printed on your bank passbook."))
    if not bank:
        issues.append(_bank_issue("BANK_MISSING_NAME", "bank_name", "", "missing", "error",
                                  "Bank name is required.",
                                  "Select or type your bank name (or enter IFSC for lookup)."))
    if not branch:
        issues.append(_bank_issue("BANK_MISSING_BRANCH", "branch_name", "", "missing", "warning",
                                  "Branch name is recommended for verification.",
                                  "Enter your home branch name as shown on your passbook."))
    if not acc and not has_existing_encrypted_account:
        issues.append(_bank_issue("BANK_MISSING_ACC", "account_number", "", "missing", "critical",
                                  "Bank account number is required for direct-benefit services.",
                                  "Enter your 9 to 18 digit account number (digits only)."))
    if not ifsc:
        issues.append(_bank_issue("BANK_MISSING_IFSC", "ifsc_code", "", "missing", "error",
                                  "IFSC code is required.",
                                  "Enter your 11-character IFSC code (e.g., SBIN0001234)."))
    if not acc_type:
        issues.append(_bank_issue("BANK_MISSING_TYPE", "account_type", "", "missing", "warning",
                                  "Account type is not specified.",
                                  "Choose Savings, Current, or Joint."))

    # Account number format & confirmation match
    confirm_matched = False
    if acc:
        if not ACCOUNT_REGEX.match(acc):
            issues.append(_bank_issue("BANK_INVALID_ACC_FMT", "account_number", mask_account_number(acc),
                                      "format", "error",
                                      "Account number must contain 9 to 18 numeric digits only.",
                                      "Remove spaces, dashes, or letters and re-enter the account number."))
        if acc_confirm:
            if acc != acc_confirm:
                issues.append(_bank_issue("BANK_ACC_CONFIRM_MISMATCH", "confirm_account_number",
                                          mask_account_number(acc_confirm), "inconsistency", "critical",
                                          "Account number and confirmation account number do not match.",
                                          "Re-type both fields carefully so they match exactly."))
            else:
                confirm_matched = True
        else:
            issues.append(_bank_issue("BANK_CONFIRM_MISSING", "confirm_account_number", "",
                                      "missing", "error",
                                      "Please confirm your account number by entering it again.",
                                      "Re-enter the same account number in the confirmation box."))
    elif has_existing_encrypted_account:
        confirm_matched = True

    # IFSC format + reference lookup
    ifsc_ref = None
    if ifsc:
        if not IFSC_REGEX.match(ifsc):
            issues.append(_bank_issue("BANK_INVALID_IFSC_FMT", "ifsc_code", ifsc,
                                      "format", "error",
                                      "IFSC code must be 11 characters: 4 letters, '0', then 6 alphanumeric characters (e.g., SBIN0001234).",
                                      "Verify the IFSC code printed on the first page of your passbook."))
        else:
            ifsc_ref = lookup_ifsc(ifsc)
            if not ifsc_ref:
                issues.append(_bank_issue("BANK_IFSC_NOT_IN_REF", "ifsc_code", ifsc,
                                          "banking", "warning",
                                          "IFSC format is valid, but code was not found in the local demo branch directory.",
                                          "Double-check the branch IFSC or proceed for manual review.",
                                          certainty="uncertain_ai", confidence=0.75))
            else:
                # Check bank name consistency with IFSC lookup
                if bank and compare_names(bank, ifsc_ref.bank_name)["score"] < 0.65:
                    issues.append(_bank_issue(
                        "BANK_IFSC_NAME_MISMATCH", "bank_name", bank, "inconsistency", "warning",
                        f"Entered bank name '{bank}' differs from IFSC directory bank '{ifsc_ref.bank_name}'.",
                        f"Verify whether your bank should be '{ifsc_ref.bank_name}'.",
                        extracted_value=ifsc_ref.bank_name,
                        certainty="potential_inconsistency",
                        confidence=0.88,
                    ))

    # Account holder vs Applicant name comparison
    name_cmp = compare_names(applicant_name, holder) if (applicant_name and holder) else {"match": "missing", "score": 0.0, "reason": "Name missing"}
    if applicant_name and holder and name_cmp["match"] != "exact":
        sev = "warning" if name_cmp["score"] >= 0.72 else "error"
        issues.append(_bank_issue(
            "BANK_HOLDER_NAME_DIFF", "account_holder_name", holder, "inconsistency", sev,
            f"Bank account holder '{holder}' differs slightly from applicant name '{applicant_name}'. ({name_cmp['reason']})",
            f"Verify that both refer to the same individual or update '{applicant_name}' after checking documents.",
            extracted_value=applicant_name,
            certainty="potential_inconsistency",
            confidence=name_cmp["score"],
        ))

    # Cross-document check against uploaded bank passbook OCR
    if ocr_bank_fields:
        if ocr_bank_fields.get("ifsc_code") and ifsc and ocr_bank_fields["ifsc_code"].upper() != ifsc:
            issues.append(_bank_issue(
                "BANK_OCR_IFSC_MISMATCH", "ifsc_code", ifsc, "inconsistency", "error",
                f"Entered IFSC '{ifsc}' does not match passbook OCR IFSC '{ocr_bank_fields['ifsc_code']}'.",
                f"Verify the IFSC code on your uploaded passbook ({ocr_bank_fields['ifsc_code']}).",
                extracted_value=ocr_bank_fields["ifsc_code"],
                certainty="potential_inconsistency",
                confidence=0.90,
            ))
        if ocr_bank_fields.get("account_number") and acc:
            ocr_acc = re.sub(r"\D", "", ocr_bank_fields["account_number"])
            if ocr_acc and ocr_acc != acc:
                issues.append(_bank_issue(
                    "BANK_OCR_ACC_MISMATCH", "account_number", mask_account_number(acc),
                    "inconsistency", "critical",
                    f"Entered account ({mask_account_number(acc)}) differs from passbook OCR account ({mask_account_number(ocr_acc)}).",
                    "Verify the account number carefully against your passbook.",
                    extracted_value=mask_account_number(ocr_acc),
                    certainty="potential_inconsistency",
                    confidence=0.92,
                ))
        if ocr_bank_fields.get("full_name") and holder:
            ocr_name_cmp = compare_names(holder, ocr_bank_fields["full_name"])
            if ocr_name_cmp["match"] != "exact":
                issues.append(_bank_issue(
                    "BANK_OCR_HOLDER_DIFF", "account_holder_name", holder, "inconsistency", "warning",
                    f"Account holder '{holder}' differs from passbook OCR name '{ocr_bank_fields['full_name']}'.",
                    "Confirm the exact account holder name printed on the passbook.",
                    extracted_value=ocr_bank_fields["full_name"],
                    certainty="potential_inconsistency",
                    confidence=ocr_name_cmp["score"],
                ))

    critical_or_error = any(i["severity"] in ("critical", "error") for i in issues)
    if critical_or_error:
        basic_format_status = "errors_found"
        overall_status = "Manual Review Required"
    elif issues:
        basic_format_status = "format_valid_with_warnings"
        overall_status = "Format Validated"
    else:
        basic_format_status = "format_valid"
        overall_status = "Information Matched" if (ocr_bank_fields and name_cmp["match"] == "exact") else "Format Validated"

    return {
        "basic_format_status": basic_format_status,
        "confirm_matched": confirm_matched,
        "ifsc_reference": ifsc_ref.to_dict() if ifsc_ref else None,
        "name_match_score": name_cmp["score"],
        "name_match_status": name_cmp["match"],
        "recommended_status": overall_status,
        "issues": issues,
        "note": "Basic format validation does NOT verify actual bank account ownership.",
    }


def _bank_issue(
    rule_code: str,
    field_name: str,
    entered_value: str,
    category: str,
    severity: str,
    explanation: str,
    suggestion: str,
    extracted_value: Optional[str] = None,
    certainty: str = "confirmed_format_error",
    confidence: Optional[float] = 1.0,
) -> dict:
    return {
        "field_name": field_name,
        "entered_value": entered_value,
        "extracted_value": extracted_value,
        "category": category,
        "severity": severity,
        "detection_method": "banking_validation",
        "rule_code": rule_code,
        "certainty_label": certainty,
        "confidence": confidence,
        "explanation_en": explanation,
        "explanation_hi": f"[बैंकिंग जाँच] {explanation}",
        "explanation_te": f"[బ్యాంకింగ్ తనిఖీ] {explanation}",
        "suggestion_en": suggestion,
        "suggestion_hi": suggestion,
        "suggestion_te": suggestion,
    }
