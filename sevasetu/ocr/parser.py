"""Document field parsing, classification, and expiry extraction from OCR text."""
import re
from datetime import date, datetime
from typing import Optional

DOC_CLASS_KEYWORDS = {
    "identity_proof": ["identity", "aadhaar", "voter", "passport", "driving", "id card", "demo-id", "date of birth", "dob"],
    "income_certificate": ["income certificate", "annual income", "family income", "revenue department", "income declaration", "salary slip"],
    "income_declaration": ["income declaration", "salary slip", "annual income", "gross salary", "monthly salary"],
    "bank_passbook": ["passbook", "ifsc", "account no", "account number", "branch", "cancelled cheque", "account holder", "bank name"],
    "address_proof": ["address proof", "utility bill", "electricity", "domicile", "ration card", "pin code"],
    "community_supporting_doc": ["community", "caste certificate", "category", "sub-community", "scheduled"],
}


def classify_document(text: str, declared_type: str = "") -> str:
    low = (text or "").lower()
    best_cls = "unknown"
    best_score = 0
    for doc_cls, keywords in DOC_CLASS_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in low)
        if score > best_score:
            best_score = score
            best_cls = doc_cls
    return best_cls if best_score > 0 else (declared_type or "unknown")


def parse_date_string(raw: str) -> Optional[date]:
    if not raw:
        return None
    s = raw.strip().replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%d-%B-%Y", "%m-%d-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def extract_structured_fields(text: str) -> dict:
    """Extract common public-service application fields from OCR text."""
    fields = {}
    if not text:
        return fields

    patterns = {
        "full_name": [
            r"(?:Account\s+Holder(?:\s+Name)?|Applicant\s+Name|Full\s+Name|Name)\s*[:\-]\s*([A-Za-z][A-Za-z.\s]{2,50})",
        ],
        "father_name": [
            r"(?:Father(?:'s)?\s*Name|Guardian(?:\s+Name)?|S/O|D/O)\s*[:\-]\s*([A-Za-z][A-Za-z.\s]{2,50})",
        ],
        "date_of_birth": [
            r"(?:Date\s+of\s+Birth|DOB)\s*[:\-]\s*([0-9]{4}[-/][0-9]{2}[-/][0-9]{2}|[0-9]{2}[-/][0-9]{2}[-/][0-9]{4})",
        ],
        "annual_income": [
            r"(?:Annual\s+(?:Family\s+)?Income|Total\s+Income)\s*[:\-]?\s*(?:INR|Rs\.?|₹)?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
        ],
        "ifsc_code": [
            r"(?:IFSC(?:\s*Code)?)\s*[:\-]\s*([A-Za-z]{4}0[A-Za-z0-9]{6})",
            r"\b([A-Z]{4}0[A-Z0-9]{6})\b",
        ],
        "account_number": [
            r"(?:Account\s*(?:Number|No\.?)|A/C\s*(?:No\.?)?)\s*[:\-]\s*([0-9\s]{9,22})",
        ],
        "bank_name": [
            r"(?:Bank\s*Name|Bank)\s*[:\-]\s*([A-Za-z][A-Za-z\s]{2,45})",
        ],
        "branch_name": [
            r"(?:Branch(?:\s*Name)?)\s*[:\-]\s*([A-Za-z0-9][A-Za-z0-9\s,.-]{2,45})",
        ],
        "pin_code": [
            r"(?:PIN(?:\s*Code)?|Postal\s*Code)\s*[:\-]\s*([1-9][0-9]{5})",
        ],
        "id_document_number": [
            r"(?:ID\s*(?:Number|No\.?|Ref)|Document\s*No\.?)\s*[:\-]\s*([A-Za-z0-9\-]{5,24})",
        ],
        "community": [
            r"(?:Community|Category|Caste\s*Category)\s*[:\-]\s*(SC|ST|OBC|EWS|General)",
        ],
        "issue_date": [
            r"(?:Issue\s*Date|Issued\s*On)\s*[:\-]\s*([0-9]{4}[-/][0-9]{2}[-/][0-9]{2}|[0-9]{2}[-/][0-9]{2}[-/][0-9]{4})",
        ],
        "expiry_date": [
            r"(?:Valid\s*(?:Until|Till|Upto)|Expiry\s*Date|Expires\s*On)\s*[:\-]\s*([0-9]{4}[-/][0-9]{2}[-/][0-9]{2}|[0-9]{2}[-/][0-9]{2}[-/][0-9]{4})",
        ],
    }

    for key, regex_list in patterns.items():
        for rx in regex_list:
            m = re.search(rx, text, re.IGNORECASE)
            if m:
                val = m.group(1).strip().splitlines()[0].strip(" ,:;")
                if key == "full_name":
                    # Preserve single-letter initial periods like "Rajesh K."
                    import re as _re
                    if not _re.search(r"\b[A-Za-z]\.$", val):
                        val = val.rstrip(".")
                if key == "annual_income":
                    val = re.sub(r"[^0-9.]", "", val)
                elif key == "account_number":
                    val = re.sub(r"\s+", "", val)
                elif key == "ifsc_code":
                    val = val.upper()
                elif key in ("date_of_birth", "issue_date", "expiry_date"):
                    dt = parse_date_string(val)
                    if dt:
                        val = dt.isoformat()
                if val:
                    fields[key] = val
                    break

    # Normalize full name trailing label fragments
    if "full_name" in fields:
        fields["full_name"] = re.split(r"\s+(?:DOB|Date|Father|ID|Bank|IFSC|Annual)\b", fields["full_name"], maxsplit=1)[0].strip()

    return fields
