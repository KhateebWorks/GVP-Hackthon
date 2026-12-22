"""Transparent 0-100 Application Readiness Score Engine & Report Comparison Diff."""


def categorize_score(score: float) -> str:
    if score >= 90:
        return "Ready for Final Review"
    if score >= 70:
        return "Minor Issues Remaining"
    if score >= 40:
        return "Needs Attention"
    return "Major Corrections Required"


def calculate_readiness_score(
    service,
    field_results: list[dict],
    doc_requirements: list,
    uploaded_docs: list,
    comparisons: list[dict],
) -> tuple[float, str, dict]:
    """Calculate transparent weighted readiness score (0-100) with itemized deductions.

    Does NOT penalize users for checks that could not be performed (e.g., unavailable external API).
    """
    score = 100.0
    deductions: list[dict] = []

    # 1. Missing required fields (up to -35)
    missing_fields = [r for r in field_results if r["status"] == "missing"]
    if missing_fields:
        penalty = min(35.0, sum(8.0 if r["severity"] == "critical" else 5.0 for r in missing_fields))
        score -= penalty
        deductions.append({
            "category": "Missing Required Fields",
            "count": len(missing_fields),
            "points": -round(penalty, 1),
            "reason": ", ".join(r["title"].replace("Missing Required Field: ", "") for r in missing_fields[:5]),
        })

    # 2. Invalid fields / eligibility failures (up to -30)
    invalid_fields = [r for r in field_results if r["category"] in ("field", "eligibility", "banking") and r["status"] == "invalid"]
    if invalid_fields:
        penalty = min(30.0, sum(10.0 if r["severity"] == "critical" else 6.0 for r in invalid_fields))
        score -= penalty
        deductions.append({
            "category": "Invalid Field / Eligibility Rules",
            "count": len(invalid_fields),
            "points": -round(penalty, 1),
            "reason": ", ".join(r["title"].replace("Validation Failed: ", "") for r in invalid_fields[:5]),
        })

    # 3. Missing mandatory documents (up to -25)
    uploaded_types = {d.doc_type for d in uploaded_docs}
    missing_docs = [req for req in doc_requirements if req.is_mandatory and req.doc_type not in uploaded_types]
    if missing_docs:
        penalty = min(25.0, 10.0 * len(missing_docs))
        score -= penalty
        deductions.append({
            "category": "Missing Mandatory Documents",
            "count": len(missing_docs),
            "points": -round(penalty, 1),
            "reason": ", ".join(d.display_name for d in missing_docs[:5]),
        })

    # 4. Document quality issues (up to -15)
    poor_docs = [d for d in uploaded_docs if d.quality_status in ("poor", "corrupt")]
    warn_docs = [d for d in uploaded_docs if d.quality_status == "warning"]
    if poor_docs or warn_docs:
        penalty = min(15.0, (7.0 * len(poor_docs)) + (3.0 * len(warn_docs)))
        score -= penalty
        deductions.append({
            "category": "Document Quality & Readability",
            "count": len(poor_docs) + len(warn_docs),
            "points": -round(penalty, 1),
            "reason": f"{len(poor_docs)} poor/unreadable, {len(warn_docs)} warning(s).",
        })

    # 5. Cross-document mismatches vs uncertain reviews (up to -30)
    confirmed_mismatches = [c for c in comparisons if c["result"] == "mismatch"]
    reviews = [c for c in comparisons if c["result"] == "review"]
    if confirmed_mismatches:
        penalty = min(25.0, sum(
            12.0 if c["canonical_key"] in ("date_of_birth", "applicant_name", "account_number", "ifsc_code") else 7.0
            for c in confirmed_mismatches
        ))
        score -= penalty
        deductions.append({
            "category": "Confirmed Cross-Document Mismatches",
            "count": len(confirmed_mismatches),
            "points": -round(penalty, 1),
            "reason": ", ".join(sorted({c["source_a_label"] for c in confirmed_mismatches})[:5]),
        })
    if reviews:
        penalty = min(10.0, 3.0 * len(reviews))
        score -= penalty
        deductions.append({
            "category": "Items Needing Manual Review",
            "count": len(reviews),
            "points": -round(penalty, 1),
            "reason": f"{len(reviews)} comparison(s) flagged for review (fuzzy/ambiguous).",
        })

    score = round(max(0.0, min(100.0, score)), 1)
    category = categorize_score(score)
    breakdown = {
        "starting_score": 100.0,
        "final_score": score,
        "category": category,
        "deductions": deductions,
        "note": "Internal readiness indicator only — not a prediction of government approval. Unverifiable external checks carry zero penalty.",
    }
    return score, category, breakdown


def diff_validation_sessions(old_session, new_session) -> dict:
    """Compare an earlier validation session with a newer one."""
    def _issue_key(r) -> str:
        return f"{r.category}:{r.field_key or r.canonical_key or ''}:{r.title}"

    old_issues = {_issue_key(r): r for r in old_session.results if r.status != "valid"}
    new_issues = {_issue_key(r): r for r in new_session.results if r.status != "valid"}

    resolved = [r for k, r in old_issues.items() if k not in new_issues]
    introduced = [r for k, r in new_issues.items() if k not in old_issues]
    pending = [r for k, r in new_issues.items() if k in old_issues]

    return {
        "old_score": old_session.readiness_score,
        "new_score": new_session.readiness_score,
        "score_delta": round(new_session.readiness_score - old_session.readiness_score, 1),
        "resolved": resolved,
        "introduced": introduced,
        "pending": pending,
    }
