"""Comprehensive pytest suite covering all 10 SevaSetu AI demonstration scenarios,
semantic field mapping, banking checks, RBAC/admin, APIs, and PDF generation."""
import io
from pathlib import Path

import pytest
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from sevasetu import create_app
from sevasetu.engine.assistant import answer_assistant_question
from sevasetu.engine.semantic_mapper import SemanticFieldMapper
from sevasetu.models import Application, CorrectionSuggestion, Service, User, db


def _make_pdf_bytes(lines: list[str]) -> io.BytesIO:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica", 12)
    y = 780
    for line in lines:
        c.drawString(50, y, line)
        y -= 24
    c.save()
    buf.seek(0)
    return buf


def _make_blank_png_bytes() -> io.BytesIO:
    buf = io.BytesIO()
    img = Image.new("RGB", (500, 300), color=(250, 250, 250))
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


@pytest.fixture
def app(tmp_path):
    application = create_app("testing")
    application.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    application.config["REPORT_FOLDER"] = str(tmp_path / "reports")
    yield application


@pytest.fixture
def client(app):
    return app.test_client()


def _login(client, email, password):
    return client.post("/auth/login", data={"email": email, "password": password}, follow_redirects=True)


def test_public_pages_and_health(client):
    for url in ("/", "/services", "/how-it-works", "/features", "/about", "/api/v1/health"):
        assert client.get(url).status_code == 200


def test_semantic_field_mapping_and_ambiguity(app):
    with app.app_context():
        mapper = SemanticFieldMapper()
        assert mapper.resolve("Candidate Name").canonical_key == "applicant_name"
        assert mapper.resolve("Full Name").canonical_key == "applicant_name"
        assert mapper.resolve("DOB").canonical_key == "date_of_birth"
        assert mapper.resolve("Account Holder").canonical_key == "account_holder_name"
        # Ambiguous label must NOT be marked confirmed
        amb = mapper.resolve("Parent/Guardian Name")
        assert amb.status == "ambiguous"
        assert amb.confidence == "ambiguous"


def test_scenario_1_correct_application_high_score(client, app):
    _login(client, "demo@sevasetu.ai", "Demo@123")
    with app.app_context():
        svc = Service.query.filter_by(slug="ap-eapcet").first()
        svc_id = svc.id

    resp = client.post("/api/v1/applications", json={
        "service_id": svc_id,
        "values": {
            "full_name": "Sree Hasini",
            "father_name": "Ramesh Kumar",
            "dob": "2005-05-15",
            "gender": "Female",
            "mobile": "9876543210",
            "email": "hasini@example.com",
            "address": "12 MG Road",
            "state": "Andhra Pradesh",
            "district": "Visakhapatnam",
            "pin_code": "530001",
            "category": "BC-B",
            "institution_name": "Govt Junior College",
            "stream": "Engineering (E)",
        },
    })
    assert resp.status_code == 201
    app_id = resp.get_json()["id"]

    # Upload matching SSC memo & Birth certificate
    ssc_pdf = _make_pdf_bytes(["Full Name: Sree Hasini", "Father's Name: Ramesh Kumar", "Date of Birth: 15-05-2005", "Gender: Female"])
    birth_pdf = _make_pdf_bytes(["Name of Applicant: Sree Hasini", "DOB: 15-05-2005"])
    assert client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "ssc_memo", "document": (ssc_pdf, "ssc.pdf")}).status_code == 201
    assert client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "birth_cert", "document": (birth_pdf, "birth.pdf")}).status_code == 201

    val = client.post(f"/api/v1/applications/{app_id}/validate").get_json()
    assert val["readiness_score"] >= 90
    assert val["summary"]["mismatches"] == 0


def test_scenario_2_and_3_name_and_dob_mismatch_plus_correction_workflow(client, app):
    _login(client, "demo@sevasetu.ai", "Demo@123")
    with app.app_context():
        svc_id = Service.query.filter_by(slug="ap-eapcet").first().id

    app_id = client.post("/api/v1/applications", json={
        "service_id": svc_id,
        "values": {
            "full_name": "Sree Hasini",
            "father_name": "Ramesh Kumar",
            "dob": "2005-05-15",
            "gender": "Female",
            "mobile": "9876543210",
            "email": "hasini@example.com",
            "address": "12 MG Road",
            "state": "AP",
            "district": "Vizag",
            "pin_code": "530001",
            "category": "BC-B",
            "institution_name": "GJC",
            "stream": "Engineering (E)",
        },
    }).get_json()["id"]

    # Scenario 2: Name variation -> review
    ssc = _make_pdf_bytes(["Full Name: Sree Hasini R", "DOB: 15-06-2005"])
    client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "ssc_memo", "document": (ssc, "ssc.pdf")})
    val = client.post(f"/api/v1/applications/{app_id}/validate").get_json()
    results_by_key = {c["canonical_key"]: c["result"] for c in val["comparisons"]}
    assert results_by_key["applicant_name"] == "review"
    assert results_by_key["date_of_birth"] == "mismatch"

    # Scenario 8: Accept DOB correction & Scenario 9: Reject Name suggestion
    with app.app_context():
        dob_s = CorrectionSuggestion.query.filter_by(application_id=app_id, field_key="dob", decision="pending").first()
        name_s = CorrectionSuggestion.query.filter_by(application_id=app_id, field_key="full_name", decision="pending").first()
        assert dob_s is not None and name_s is not None
        dob_sid, name_sid = dob_s.id, name_s.id

    r_acc = client.post(f"/api/v1/applications/{app_id}/suggestions/{dob_sid}", json={"decision": "accepted"})
    assert r_acc.status_code == 200
    r_rej = client.post(f"/api/v1/applications/{app_id}/suggestions/{name_sid}", json={"decision": "rejected"})
    assert r_rej.status_code == 200

    with app.app_context():
        a = db.session.get(Application, app_id)
        assert a.values_dict()["dob"] == "15-06-2005"
        assert a.values_dict()["full_name"] == "Sree Hasini"  # preserved on reject


def test_scenario_4_5_missing_and_unreadable_doc(client, app):
    _login(client, "demo@sevasetu.ai", "Demo@123")
    with app.app_context():
        svc_id = Service.query.filter_by(slug="ap-eapcet").first().id

    app_id = client.post("/api/v1/applications", json={"service_id": svc_id, "values": {"full_name": "Test User"}}).get_json()["id"]
    up = client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "ssc_memo", "document": (_make_blank_png_bytes(), "blank.png")})
    assert up.status_code == 201
    assert up.get_json()["quality_status"] == "poor"

    val = client.post(f"/api/v1/applications/{app_id}/validate").get_json()
    assert val["readiness_score"] < 70
    assert any(d["category"] == "Missing Mandatory Documents" for d in val["score_breakdown"]["deductions"])


def test_scenario_6_banking_mismatch_and_masking(client, app):
    _login(client, "demo@sevasetu.ai", "Demo@123")
    with app.app_context():
        svc_id = Service.query.filter_by(slug="dbt-bank-verification").first().id

    app_id = client.post("/api/v1/applications", json={
        "service_id": svc_id,
        "values": {
            "full_name": "Sree Hasini",
            "account_holder_name": "Sree Hasini",
            "account_number": "123456789012",
            "ifsc_code": "SBIN0001234",
            "bank_name": "SBI",
            "mobile": "9876543210",
        },
    }).get_json()["id"]
    pb = _make_pdf_bytes(["Account Holder: Sree Hasini R", "A/C No: 123456789012", "IFSC Code: SBIN0001234"])
    client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "bank_passbook", "document": (pb, "passbook.pdf")})
    val = client.post(f"/api/v1/applications/{app_id}/validate").get_json()
    acc_cmp = [c for c in val["comparisons"] if c["canonical_key"] == "account_number"][0]
    assert acc_cmp["source_a"]["value"] == "********9012"
    holder_cmp = [c for c in val["comparisons"] if c["canonical_key"] == "account_holder_name"][0]
    assert holder_cmp["result"] == "review"


def test_scenario_7_multi_doc_conflict(client, app):
    _login(client, "demo@sevasetu.ai", "Demo@123")
    with app.app_context():
        svc_id = Service.query.filter_by(slug="ap-eapcet").first().id

    app_id = client.post("/api/v1/applications", json={"service_id": svc_id, "values": {"full_name": "Sree Hasini", "dob": "2005-05-15"}}).get_json()["id"]
    d1 = _make_pdf_bytes(["Full Name: Sree Hasini", "DOB: 15-05-2005"])
    d2 = _make_pdf_bytes(["Name of Applicant: Sree Hasini", "Birth Date: 15-06-2005"])
    client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "ssc_memo", "document": (d1, "ssc.pdf")})
    client.post(f"/api/v1/applications/{app_id}/documents", data={"doc_type": "birth_cert", "document": (d2, "birth.pdf")})
    val = client.post(f"/api/v1/applications/{app_id}/validate").get_json()
    assert any(c["type"] == "doc_vs_doc" and c["canonical_key"] == "date_of_birth" for c in val["comparisons"])


def test_scenario_10_assistant_offline_and_multilingual():
    for lang in ("en", "te", "hi"):
        res = answer_assistant_question("Explain date of birth mismatch", lang=lang)
        assert res["engine"] == "deterministic-rule-assistant"
        assert len(res["answer"]) > 10


def test_multilingual_comparison_and_findings_translation():
    from types import SimpleNamespace
    from sevasetu.i18n import translate_badge, translate_comparison, translate_validation_result

    cmp_obj = SimpleNamespace(
        comparison_type="manual_vs_doc",
        canonical_key="father_name",
        source_a_name="Application Form",
        source_a_label="Father's Name",
        source_a_value="Mohammed Abdul Aslam",
        source_b_name="Birth Cert (aadhar.pdf)",
        source_b_label="S/O",
        source_b_value="Mohammed Abdul Aslam, 4-34",
        alias_version=1,
        explanation="Possible spelling/initial variation (76.9% similar). Please verify manually.",
    )
    res_obj = SimpleNamespace(
        title="Document Quality Alert: Inter_marks_memo.pdf",
        message="No embedded text layer found in PDF (it may be a scanned image).",
        recommended_action="Upload a clearer, well-lit scan or text-searchable PDF.",
    )
    assert translate_badge("match", "te") == "సరిపోయింది"
    assert translate_badge("review", "hi") == "समीक्षा आवश्यक"
    assert "76.9%" in translate_comparison(cmp_obj, "te")["explanation"]
    assert "దరఖాస్తు" in translate_comparison(cmp_obj, "te")["source_a_name"]
    assert "పత్రం నాణ్యత హెచ్చరిక" in translate_validation_result(res_obj, "te")["title"]
    assert "दस्तावेज़ गुणवत्ता चेतावनी" in translate_validation_result(res_obj, "hi")["title"]


def test_real_world_so_splitting_and_fallback_patterns(app):
    from sevasetu.engine.doc_processor import _parse_key_values_from_text

    sample_text = "\n".join([
        "S/O: Mohammed Abdul Aslam, 4-34, Sundar Nagar, Visakhapatnam",
        "DOB 15/05/2005",
        "Male",
        "Branch Code SBIN0001234",
        "530001",
    ])
    with app.app_context():
        fields = _parse_key_values_from_text(sample_text, 90.0)
    by_key = {f.canonical_key: f.value for f in fields if f.canonical_key}
    assert by_key["father_name"] == "Mohammed Abdul Aslam"
    assert "4-34, Sundar Nagar" in by_key["address"]
    assert by_key["date_of_birth"] == "15/05/2005"
    assert by_key["gender"] == "Male"
    assert by_key["ifsc_code"] == "SBIN0001234"
    assert by_key["pin_code"] == "530001"


def test_catalog_language_sync_and_exclusive_filtering(client):
    # Toggle to Hindi and inspect Service Catalog
    client.get("/lang/hi")
    html_hi = client.get("/services").get_data(as_text=True)
    assert "सभी श्रेणियां" in html_hi
    assert "इंजीनियरिंग, कृषि और फार्मेसी प्रवेश परीक्षा" in html_hi

    # Exclusive category filter: only Entrance Examinations visible
    html_filtered = client.get("/services?category=entrance-exams").get_data(as_text=True)
    assert 'data-category="entrance-exams"' in html_filtered
    assert 'data-category="certificates"' not in html_filtered
    assert 'data-category="banking"' not in html_filtered

    # Toggle to Telugu and check activeLanguage in assistant API
    client.get("/lang/te")
    html_te = client.get("/services").get_data(as_text=True)
    assert "అన్ని వర్గాలు" in html_te
    ai_res = client.post("/api/v1/assistant", json={"question": "DOB mismatch", "activeLanguage": "te"}).get_json()
    assert ai_res["language"] == "te"
    assert "పుట్టిన తేదీ" in ai_res["answer"]


def test_simplified_correction_assistant_messages():
    from types import SimpleNamespace
    from sevasetu.i18n import translate, translate_suggestion

    s = SimpleNamespace(
        field_key="dob",
        error_type="date_of_birth_mismatch",
        source_document="Birth Certificate (birth.pdf)",
        current_value="15-05-2005",
        suggested_value="15-06-2005",
        reason="canonical field alias v1",
    )
    en_tr = translate_suggestion(s, "en")
    assert en_tr["reason"] == "The Date of Birth you entered does not match the one found in your Birth Certificate (birth.pdf)."
    assert "canonical" not in en_tr["reason"].lower()
    assert "alias" not in en_tr["reason"].lower()

    te_tr = translate_suggestion(s, "te")
    assert "పుట్టిన తేదీ" in te_tr["reason"] and "సరిపోలడం లేదు" in te_tr["reason"]

    hi_tr = translate_suggestion(s, "hi")
    assert "जन्म तिथि" in hi_tr["reason"] and "मेल नहीं खाता" in hi_tr["reason"]

    assert translate("btn_accept_suggested", "en") == "Use Document Value"
    assert translate("btn_keep_existing", "en") == "Keep My Entry"
    assert translate("btn_accept_suggested", "te") == "పత్రం విలువను ఉపయోగించండి"
    assert translate("btn_keep_existing", "hi") == "मेरी प्रविष्टि रखें"


def test_pdf_report_download_and_admin_rbac(client, app):
    # Citizen blocked from admin
    _login(client, "demo@sevasetu.ai", "Demo@123")
    assert client.get("/admin/").status_code == 403

    with app.app_context():
        svc_id = Service.query.filter_by(slug="income-certificate").first().id
    app_id = client.post("/api/v1/applications", json={"service_id": svc_id, "values": {"full_name": "Sree Hasini"}}).get_json()["id"]
    client.post(f"/api/v1/applications/{app_id}/validate")
    pdf_resp = client.get(f"/dashboard/applications/{app_id}/report/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.data[:4] == b"%PDF"

    # Admin allowed
    client.get("/auth/logout")
    _login(client, "admin@sevasetu.ai", "Admin@123")
    assert client.get("/admin/").status_code == 200
    assert client.get("/admin/aliases").status_code == 200
    assert client.get("/admin/audit-logs").status_code == 200
