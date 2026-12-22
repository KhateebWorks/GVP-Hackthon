"""Duplicate application detector (exact + fuzzy matching; never auto-rejects)."""
from sevasetu.models import Application
from sevasetu.validation.fuzzy import compare_names, normalize_text


def find_duplicate_applications(app: Application) -> list[dict]:
    """Compare current application against other applications for the same service."""
    candidates = (
        Application.query.filter(
            Application.id != app.id,
            Application.service_id == app.service_id,
        )
        .limit(200)
        .all()
    )
    fd = app.form_data()
    name = fd.get("full_name", "")
    dob = normalize_text(fd.get("date_of_birth", ""))
    phone = normalize_text(fd.get("phone", ""))
    email = normalize_text(fd.get("email", ""))

    matches = []
    for other in candidates:
        ofd = other.form_data()
        o_name = ofd.get("full_name", "")
        o_dob = normalize_text(ofd.get("date_of_birth", ""))
        o_phone = normalize_text(ofd.get("phone", ""))
        o_email = normalize_text(ofd.get("email", ""))

        name_cmp = compare_names(name, o_name)
        score = 0.0
        reasons = []

        if name and o_name and name_cmp["score"] >= 0.85:
            score += 0.45
            reasons.append("Matching applicant name")
        if dob and o_dob and dob == o_dob:
            score += 0.25
            reasons.append("Same date of birth")
        if phone and o_phone and phone == o_phone:
            score += 0.20
            reasons.append("Same phone number")
        if email and o_email and email == o_email:
            score += 0.15
            reasons.append("Same email address")

        score = min(1.0, round(score, 2))
        if score >= 0.70:
            match_type = "exact" if score >= 0.95 else "potential_similar"
            matches.append({
                "application_id": other.id,
                "reference_no": other.reference_no,
                "status": other.status,
                "similarity_score": score,
                "match_type": match_type,
                "reasons": reasons,
                "same_applicant": other.applicant_id == app.applicant_id,
            })

    matches.sort(key=lambda x: x["similarity_score"], reverse=True)
    return matches[:5]
