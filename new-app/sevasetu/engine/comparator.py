"""Manual Data vs Document & Multi-Document Cross-Verification Engine.

Compares semantically mapped values (canonical keys) using normalization, date
normalization, phone/numeric normalization, and fuzzy similarity matching while
preserving original labels and source locations.
"""
import re
from difflib import SequenceMatcher

from sevasetu.engine.validator import mask_account_number, parse_date_flexible

try:
    from rapidfuzz import fuzz as rf_fuzz
except ImportError:
    rf_fuzz = None


def _norm_text(val: str | None) -> str:
    if not val:
        return ""
    s = str(val).lower().strip()
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _norm_phone(val: str | None) -> str:
    digits = re.sub(r"\D", "", str(val or ""))
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits


def _norm_number(val: str | None) -> str:
    cleaned = re.sub(r"[^\d.]", "", str(val or ""))
    try:
        num = float(cleaned)
        return str(int(num)) if num.is_integer() else f"{num:.2f}"
    except ValueError:
        return _norm_text(val)


def _similarity(a: str, b: str) -> float:
    if not a and not b:
        return 100.0
    if not a or not b:
        return 0.0
    if rf_fuzz is not None:
        return round(float(rf_fuzz.ratio(a, b)), 1)
    return round(SequenceMatcher(None, a, b).ratio() * 100.0, 1)


def compare_values(canonical_key: str, val_a: str, val_b: str, mapping_confidence: str = "confirmed") -> tuple[str, float, str]:
    """Return (result, similarity_score, short_reason).
    result is one of: 'match', 'mismatch', 'review', 'unverified'.
    """
    a_raw = (val_a or "").strip()
    b_raw = (val_b or "").strip()
    if not a_raw or not b_raw:
        return "unverified", 0.0, "One or both values are missing."

    # Ambiguous semantic mapping must never be marked as confirmed match
    if mapping_confidence == "ambiguous":
        return "review", _similarity(_norm_text(a_raw), _norm_text(b_raw)), (
            "Field label mapping is ambiguous (e.g., Parent/Guardian vs Father's Name). Needs manual review."
        )

    if canonical_key == "date_of_birth":
        da = parse_date_flexible(a_raw)
        db_ = parse_date_flexible(b_raw)
        if da and db_:
            if da == db_:
                return "match", 100.0, "Normalized dates match identically."
            return "mismatch", 0.0, f"Dates differ ({da.isoformat()} vs {db_.isoformat()})."
        sim = _similarity(_norm_text(a_raw), _norm_text(b_raw))
        return ("review", sim, "Could not parse both dates into standard format.")

    if canonical_key == "mobile_number":
        pa, pb = _norm_phone(a_raw), _norm_phone(b_raw)
        if pa == pb and pa:
            return "match", 100.0, "Normalized mobile numbers match."
        return "mismatch", _similarity(pa, pb), "Mobile numbers differ."

    if canonical_key == "ifsc_code":
        ia = re.sub(r"\s+", "", a_raw).upper()
        ib = re.sub(r"\s+", "", b_raw).upper()
        return ("match", 100.0, "IFSC codes match.") if ia == ib else ("mismatch", _similarity(ia, ib), "IFSC codes differ.")

    if canonical_key in ("account_number", "pin_code", "annual_income"):
        na = _norm_number(a_raw)
        nb = _norm_number(b_raw)
        if na == nb and na:
            return "match", 100.0, "Normalized numeric values match."
        return "mismatch", _similarity(na, nb), "Numeric values differ."

    # Text comparison (names, addresses, institutions, categories, etc.)
    na, nb = _norm_text(a_raw), _norm_text(b_raw)
    if na == nb:
        return "match", 100.0, "Values match after case, spacing, and punctuation normalization."

    sim = _similarity(na, nb)
    if canonical_key in ("applicant_name", "father_name", "account_holder_name"):
        # Never automatically treat similar names as identical!
        if sim >= 72.0:
            return "review", sim, f"Possible spelling/initial variation ({sim}% similar). Please verify manually."
        return "mismatch", sim, f"Names differ significantly ({sim}% similar)."

    if canonical_key == "address":
        if sim >= 75.0:
            return "review", sim, f"Addresses are partially similar ({sim}%). Check house/street/PIN differences."
        return "mismatch", sim, f"Addresses differ ({sim}% similar)."

    if sim >= 80.0:
        return "review", sim, f"Values are close ({sim}% similar) and need manual review."
    return "mismatch", sim, f"Values differ ({sim}% similar)."


def _display_val(canonical_key: str, val: str) -> str:
    if canonical_key == "account_number":
        return mask_account_number(val)
    return val


def run_cross_verification(service, manual_values: dict[str, str], documents: list) -> dict:
    """Compare manual application data against uploaded documents, and documents against each other.

    Returns dict with keys: 'comparisons', 'validation_results', 'suggestions'.
    """
    comparisons: list[dict] = []
    validation_results: list[dict] = []
    suggestions: list[dict] = []

    field_by_canonical = {}
    for f in service.fields:
        if f.canonical_key:
            field_by_canonical[f.canonical_key] = f

    # Collect extracted fields grouped by canonical_key across documents
    doc_entries_by_key: dict[str, list[dict]] = {}
    for doc in documents:
        doc_label = f"{doc.doc_type.replace('_', ' ').title()} ({doc.original_filename})"
        for item in doc.extracted_items:
            if not item.canonical_key or not item.extracted_value:
                continue
            doc_entries_by_key.setdefault(item.canonical_key, []).append({
                "doc": doc,
                "doc_label": doc_label,
                "original_label": item.original_label,
                "value": item.extracted_value,
                "confidence": item.confidence,
                "mapping_status": item.mapping_status,
                "alias_version": item.alias_version,
            })

    # 1. Manual Data vs Document Data
    for ck, entries in doc_entries_by_key.items():
        svc_field = field_by_canonical.get(ck)
        if not svc_field:
            continue
        manual_raw = (manual_values.get(svc_field.field_key) or "").strip()
        if not manual_raw:
            continue

        is_banking = ck in ("account_holder_name", "account_number", "ifsc_code", "bank_name")
        cmp_type = "banking" if is_banking else "manual_vs_doc"

        for entry in entries:
            m_conf = "ambiguous" if entry["mapping_status"] == "ambiguous" else "confirmed"
            result, sim, reason = compare_values(ck, manual_raw, entry["value"], m_conf)
            disp_a = _display_val(ck, manual_raw)
            disp_b = _display_val(ck, entry["value"])
            lbl_a = svc_field.label
            lbl_b = entry["original_label"]

            if lbl_a.lower() != lbl_b.lower():
                label_note = (
                    f"'{lbl_a}' in your application was compared with '{lbl_b}' in {entry['doc_label']} "
                    f"because both map to canonical field '{ck}' (alias v{entry['alias_version']})."
                )
            else:
                label_note = (
                    f"'{lbl_a}' in your application was compared with '{lbl_b}' in {entry['doc_label']} "
                    f"(canonical field '{ck}', alias v{entry['alias_version']})."
                )

            explanation = f"{label_note} {reason}"
            rec_action = (
                "No action needed — values match."
                if result == "match"
                else f"Compare your original {entry['doc_label']} with your application entry and confirm which value is correct."
            )

            comparisons.append({
                "comparison_type": cmp_type,
                "canonical_key": ck,
                "source_a_name": "Application Form",
                "source_a_label": lbl_a,
                "source_a_value": disp_a,
                "source_b_name": entry["doc_label"],
                "source_b_label": lbl_b,
                "source_b_value": disp_b,
                "result": result,
                "similarity_score": sim,
                "mapping_confidence": m_conf,
                "alias_version": entry["alias_version"],
                "explanation": explanation,
                "recommended_action": rec_action,
            })

            if result in ("mismatch", "review"):
                severity = "critical" if (result == "mismatch" and ck in ("date_of_birth", "applicant_name", "account_number", "ifsc_code")) else (
                    "high" if result == "mismatch" else "medium"
                )
                status = "invalid" if result == "mismatch" else "review"
                title = (
                    f"{lbl_a} Mismatch" if result == "mismatch" else f"{lbl_a} Needs Review"
                )
                validation_results.append({
                    "field_key": svc_field.field_key,
                    "canonical_key": ck,
                    "category": "banking" if is_banking else "cross_doc",
                    "status": status,
                    "severity": severity,
                    "title": title,
                    "message": f"Application '{disp_a}' vs {entry['doc_label']} '{disp_b}' ({result.title()}).",
                    "explanation": explanation,
                    "recommended_action": rec_action,
                    "evidence": {
                        "source_a": f"Application Form ({lbl_a})",
                        "value_a": disp_a,
                        "source_b": f"{entry['doc_label']} ({lbl_b})",
                        "value_b": disp_b,
                        "canonical_key": ck,
                        "similarity": sim,
                    },
                })
                suggestions.append({
                    "field_key": svc_field.field_key,
                    "canonical_key": ck,
                    "current_value": manual_raw,
                    "suggested_value": entry["value"],
                    "source_document": entry["doc_label"],
                    "error_type": f"{ck}_mismatch" if result == "mismatch" else f"{ck}_review",
                    "severity": severity,
                    "reason": explanation,
                    "recommended_action": (
                        "Never assume the uploaded document is automatically correct. "
                        "Verify against your official record before choosing Accept, Keep, or Manual Review."
                    ),
                })

    # 2. Multi-Document Cross-Validation (doc vs doc)
    for ck, entries in doc_entries_by_key.items():
        if len(entries) < 2:
            continue
        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                ea, eb = entries[i], entries[j]
                if ea["doc"].id == eb["doc"].id:
                    continue
                m_conf = "ambiguous" if ("ambiguous" in (ea["mapping_status"], eb["mapping_status"])) else "confirmed"
                result, sim, reason = compare_values(ck, ea["value"], eb["value"], m_conf)
                disp_a = _display_val(ck, ea["value"])
                disp_b = _display_val(ck, eb["value"])
                if result == "match":
                    continue
                explanation = (
                    f"Conflict across uploaded documents for canonical field '{ck}': "
                    f"{ea['doc_label']} ({ea['original_label']}: '{disp_a}') vs "
                    f"{eb['doc_label']} ({eb['original_label']}: '{disp_b}'). {reason}"
                )
                rec_action = "Inspect both source documents to confirm whether this is a legitimate change (e.g., updated address) or a discrepancy."
                comparisons.append({
                    "comparison_type": "doc_vs_doc",
                    "canonical_key": ck,
                    "source_a_name": ea["doc_label"],
                    "source_a_label": ea["original_label"],
                    "source_a_value": disp_a,
                    "source_b_name": eb["doc_label"],
                    "source_b_label": eb["original_label"],
                    "source_b_value": disp_b,
                    "result": result,
                    "similarity_score": sim,
                    "mapping_confidence": m_conf,
                    "alias_version": max(ea["alias_version"], eb["alias_version"]),
                    "explanation": explanation,
                    "recommended_action": rec_action,
                })
                validation_results.append({
                    "field_key": field_by_canonical[ck].field_key if ck in field_by_canonical else None,
                    "canonical_key": ck,
                    "category": "cross_doc",
                    "status": "review" if result == "review" else "warning",
                    "severity": "high" if ck in ("date_of_birth", "applicant_name", "category") else "medium",
                    "title": f"Multi-Document Conflict: {ck.replace('_', ' ').title()}",
                    "message": f"{ea['doc_label']} shows '{disp_a}' while {eb['doc_label']} shows '{disp_b}'.",
                    "explanation": explanation,
                    "recommended_action": rec_action,
                    "evidence": {
                        "source_a": ea["doc_label"],
                        "value_a": disp_a,
                        "source_b": eb["doc_label"],
                        "value_b": disp_b,
                        "canonical_key": ck,
                    },
                })

    return {
        "comparisons": comparisons,
        "validation_results": validation_results,
        "suggestions": suggestions,
    }
