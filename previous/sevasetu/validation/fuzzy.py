"""Fuzzy string matching, typo/data-entry error detection, and anomaly helpers."""
import re
from difflib import SequenceMatcher
from typing import Optional


def normalize_text(value: Optional[str]) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def similarity_ratio(a: Optional[str], b: Optional[str]) -> float:
    na, nb = normalize_text(a), normalize_text(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def compare_names(name_a: Optional[str], name_b: Optional[str]) -> dict:
    """Compare two person names gracefully handling initials like 'Rajesh K.' vs 'Rajesh Kumar'."""
    na, nb = normalize_text(name_a), normalize_text(name_b)
    if not na or not nb:
        return {"match": "missing", "score": 0.0, "reason": "Missing name value"}
    if na == nb:
        return {"match": "exact", "score": 1.0, "reason": "Exact match"}

    ta, tb = na.split(), nb.split()
    ratio = SequenceMatcher(None, na, nb).ratio()

    # Check initial-abbreviation match (e.g., "rajesh kumar" vs "rajesh k")
    if len(ta) == len(tb) and len(ta) >= 2:
        all_compat = True
        for x, y in zip(ta, tb):
            if x == y:
                continue
            if (len(x) == 1 and y.startswith(x)) or (len(y) == 1 and x.startswith(y)):
                continue
            all_compat = False
            break
        if all_compat:
            return {
                "match": "partial_initial",
                "score": max(round(ratio, 2), 0.78),
                "reason": "One name uses an abbreviated initial that matches the other name.",
            }

    # Check subset of tokens (e.g., middle name omitted)
    sa, sb = set(ta), set(tb)
    if sa and sb and (sa.issubset(sb) or sb.issubset(sa)):
        return {
            "match": "partial_token",
            "score": max(round(ratio, 2), 0.80),
            "reason": "Name tokens overlap, but a middle or last name differs.",
        }

    # Check reordered tokens (e.g. "Kumar Rajesh" vs "Rajesh Kumar")
    if sorted(ta) == sorted(tb):
        return {
            "match": "reordered",
            "score": 0.90,
            "reason": "Same name tokens appear in a different order.",
        }

    if ratio >= 0.78:
        return {
            "match": "fuzzy_close",
            "score": round(ratio, 2),
            "reason": "Names are similar and may contain a spelling variation.",
        }

    return {
        "match": "mismatch",
        "score": round(ratio, 2),
        "reason": "Names differ significantly and should be reviewed.",
    }


def detect_duplicate_chars(text: Optional[str]) -> list[str]:
    """Detect suspicious repeated characters like 'Raajeshh' or '9999999999'."""
    if not text:
        return []
    hits = []
    for m in re.finditer(r"([a-zA-Z])\1{2,}", str(text)):
        hits.append(m.group(0))
    return hits


def detect_keyboard_or_name_typos(name: Optional[str]) -> list[str]:
    """Heuristic checks for accidental digits/symbols or repeated letters in person names."""
    issues = []
    if not name:
        return issues
    s = str(name).strip()
    if re.search(r"\d", s):
        issues.append("contains_digits")
    if re.search(r"[!@#$%^&*_+=\[\]{};:<>?/\\|~`]", s):
        issues.append("contains_invalid_symbols")
    if re.search(r"([a-zA-Z])\1{2,}", s):
        issues.append("repeated_characters")
    if re.search(r"\b([A-Za-z]{2,})\s+\1\b", s, re.IGNORECASE):
        issues.append("duplicate_word")
    return issues


def detect_repeated_digit_anomaly(val: Optional[str], min_run: int = 6) -> bool:
    digits = re.sub(r"\D", "", str(val or ""))
    if not digits:
        return False
    if re.search(r"(\d)\1{" + str(min_run - 1) + r",}", digits):
        return True
    if digits in ("1234567890", "0123456789", "9876543210"):
        return True
    return False


def detect_income_outlier(annual_income: float, service_code: str) -> Optional[dict]:
    """Simple statistical z-score / domain-range anomaly flag (NOT an eligibility denial)."""
    if annual_income < 0:
        return {
            "type": "negative_income",
            "confidence": 0.99,
            "reason": "Annual income cannot be negative.",
        }
    if 0 < annual_income < 1000:
        return {
            "type": "unusually_low_income",
            "confidence": 0.72,
            "reason": "Annual income below ₹1,000 looks unusually low; verify whether monthly income or missing zeros were entered.",
        }
    if service_code in ("scholarship", "income_certificate") and annual_income > 5000000:
        return {
            "type": "unusually_high_income",
            "confidence": 0.68,
            "reason": "Entered annual income exceeds ₹50,00,000; please double-check for extra zeros.",
        }
    return None
