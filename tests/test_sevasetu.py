"""Comprehensive Pytest Suite for SevaSetu AI (PS-INFRA-03).

Covers all 18 QA scenarios + labelled synthetic precision/recall/F1 benchmark.
"""
import hashlib
import hmac
import json
from io import BytesIO
from pathlib import Path

import pytest

from config import TestConfig
from sevasetu import create_app, db
from sevasetu.models import Application, AuditLog, PaymentTransaction, Service, User
from sevasetu.ocr.generator import (
    generate_demo_bank_passbook_pdf,
    generate_demo_identity_pdf,
    generate_demo_income_pdf,
)
from sevasetu.security import hash_password, reset_rate_limits
from sevasetu.seed import seed_core
from sevasetu.validation.engine import evaluate_payload_against_rules


@pytest.fixture()
def app():
    reset_rate_limits()
    flask_app = create_app(TestConfig)
    with flask_app.app_context():
        db.create_all()
        seed_core()
        # Create test users
        from sevasetu.models import Department
        dept_edu = Department.query.filter_by(code="EDU").first()
        u_cit = User(full_name="Rajesh Kumar", email="cit@test.in", password_hash=hash_password("Citizen@123"), role="applicant")
        u_cit2 = User(full_name="Other Citizen", email="cit2@test.in", password_hash=hash_password("Citizen@123"), role="applicant")
        u_off = User(full_name="Officer EDU", email="off@test.in", password_hash=hash_password("Officer@123"), role="officer", department_id=dept_edu.id)
        u_off2 = User(full_name="Officer Unassigned", email="off2@test.in", password_hash=hash_password("Officer@123"), role="officer")
        u_adm = User(full_name="Admin User", email="adm@test.in", password_hash=hash_password("Admin@123"), role="admin")
        db.session.add_all([u_cit, u_cit2, u_off, u_off2, u_adm])
        db.session.commit()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _csrf(client):
    client.get("/")
    with client.session_transaction() as sess:
        return sess.get("csrf_token", "")


def _login(client, email, pw):
    tok = _csrf(client)
    resp = client.post("/api/auth/login", json={"email": email, "password": pw}, headers={"X-CSRF-Token": tok})
    assert resp.status_code == 200
    return _csrf(client)


def test_01_missing_fields_and_invalid_formats(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id

    res = client.post("/api/applications", json={
        "service_id": svc_id,
        "form_data": {
            "full_name": "Rajesh Kumar",
            "date_of_birth": "15/06/2004",  # bad format
            "email": "bad-email",
            "phone": "12345",
            "pin_code": "000011",
            "institution_name": "",  # missing mandatory
        },
    }, headers={"X-CSRF-Token": tok})
    assert res.status_code == 201
    app_id = res.get_json()["application"]["id"]

    vres = client.post(f"/api/applications/{app_id}/validate", headers={"X-CSRF-Token": tok})
    assert vres.status_code == 200
    codes = {i["rule_code"] for i in vres.get_json()["run"]["issues"]}
    assert "REQ_INSTITUTION_NAME" in codes
    assert "FMT_DOB_ISO" in codes
    assert "FMT_EMAIL" in codes
    assert "FMT_PHONE_IN" in codes
    assert "FMT_PIN_IN" in codes


def test_02_cross_document_ocr_inconsistency_and_expiry(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id

    app_id = client.post("/api/applications", json={
        "service_id": svc_id,
        "form_data": {
            "full_name": "Rajesh Kumar",
            "father_name": "Suresh Kumar",
            "date_of_birth": "2004-06-15",
            "email": "rajesh@example.in",
            "phone": "9876543210",
            "address": "Plot 14, Secunderabad, Hyderabad",
            "pin_code": "500003",
            "institution_name": "State College",
            "course_name": "B.Tech",
            "annual_income": "180000",
        },
    }, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]

    # Upload Identity PDF with "Rajesh K."
    id_pdf = generate_demo_identity_pdf("Rajesh K.", "2004-06-15")
    up1 = client.post(
        f"/api/applications/{app_id}/documents",
        data={"doc_type": "identity_proof", "file": (BytesIO(id_pdf), "id.pdf")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": tok},
    )
    assert up1.status_code == 201
    assert up1.get_json()["document"]["extracted_fields"]["full_name"] == "Rajesh K."

    # Upload expired Income Certificate PDF
    inc_pdf = generate_demo_income_pdf("Rajesh Kumar", "180000", "2024-03-31")
    up2 = client.post(
        f"/api/applications/{app_id}/documents",
        data={"doc_type": "income_certificate", "file": (BytesIO(inc_pdf), "inc.pdf")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": tok},
    )
    assert up2.status_code == 201
    assert up2.get_json()["document"]["is_expired"] is True

    vres = client.post(f"/api/applications/{app_id}/validate", headers={"X-CSRF-Token": tok})
    codes = {i["rule_code"] for i in vres.get_json()["run"]["issues"]}
    assert "XDOC_NAME_IDENTITY_PROOF" in codes
    assert "DOC_EXPIRED" in codes


def test_03_corrupted_and_unsupported_documents(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="income_certificate").first().id
    app_id = client.post("/api/applications", json={"service_id": svc_id, "form_data": {}}, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]

    # Unsupported extension
    bad_ext = client.post(
        f"/api/applications/{app_id}/documents",
        data={"doc_type": "identity_proof", "file": (BytesIO(b"hello"), "script.exe")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": tok},
    )
    assert bad_ext.status_code == 400

    # Fake PDF (corrupted magic bytes)
    corrupt = client.post(
        f"/api/applications/{app_id}/documents",
        data={"doc_type": "identity_proof", "file": (BytesIO(b"not really a pdf file"), "fake.pdf")},
        content_type="multipart/form-data",
        headers={"X-CSRF-Token": tok},
    )
    assert corrupt.status_code == 201
    assert corrupt.get_json()["document"]["is_valid_format"] is False
    assert corrupt.get_json()["document"]["ocr_status"] == "corrupted"


def test_04_applicant_confirmed_correction_and_audit_trail(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id
    app_id = client.post("/api/applications", json={
        "service_id": svc_id,
        "form_data": {"full_name": "Rajesh Kumar", "date_of_birth": "15/06/2004"},
    }, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]

    issues = client.post(f"/api/applications/{app_id}/validate", headers={"X-CSRF-Token": tok}).get_json()["run"]["issues"]
    dob_issue = next(i for i in issues if i["rule_code"] == "FMT_DOB_ISO")

    # Missing explicit_confirmation MUST fail
    deny = client.post(f"/api/applications/{app_id}/issues/{dob_issue['id']}/respond",
                       json={"action": "accepted", "explicit_confirmation": False}, headers={"X-CSRF-Token": tok})
    assert deny.status_code == 400

    ok = client.post(f"/api/applications/{app_id}/issues/{dob_issue['id']}/respond",
                     json={"action": "accepted", "explicit_confirmation": True}, headers={"X-CSRF-Token": tok})
    assert ok.status_code == 200
    assert ok.get_json()["form_data"]["date_of_birth"] == "2004-06-15"

    with app.app_context():
        aud = AuditLog.query.filter_by(application_id=app_id, action="correction_accepted").first()
        assert aud is not None
        assert aud.original_value_redacted == "15/06/2004"
        assert aud.new_value_redacted == "2004-06-15"


def test_05_banking_validation_ifsc_masking_and_timeout(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id
    app_id = client.post("/api/applications", json={
        "service_id": svc_id,
        "form_data": {"full_name": "Rajesh Kumar"},
    }, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]

    # Refuse prohibited credentials (ATM PIN / OTP / CVV)
    bad = client.post(f"/api/applications/{app_id}/banking",
                      json={"account_holder_name": "Rajesh Kumar", "atm_pin": "1234"}, headers={"X-CSRF-Token": tok})
    assert bad.status_code == 400

    # Bad IFSC + mismatch confirm account
    res1 = client.post(f"/api/applications/{app_id}/banking", json={
        "account_holder_name": "Rajesh K",
        "bank_name": "State Bank of India",
        "branch_name": "Main",
        "account_number": "30948271654",
        "confirm_account_number": "30948271655",
        "ifsc_code": "BADIFSC",
        "account_type": "Savings",
        "consent_given": True,
    }, headers={"X-CSRF-Token": tok})
    assert res1.status_code == 200
    b_codes = {i["rule_code"] for i in res1.get_json()["validation"]["issues"]}
    assert "BANK_ACC_CONFIRM_MISMATCH" in b_codes
    assert "BANK_INVALID_IFSC_FMT" in b_codes
    assert "•" in res1.get_json()["banking"]["account_number_masked"]
    assert "30948271654" not in json.dumps(res1.get_json()["banking"])

    # Valid IFSC + simulated external timeout
    res2 = client.post(f"/api/applications/{app_id}/banking", json={
        "account_holder_name": "Rajesh Kumar",
        "bank_name": "State Bank of India",
        "branch_name": "Secunderabad Main Branch",
        "account_number": "30948271654",
        "confirm_account_number": "30948271654",
        "ifsc_code": "SBIN0001234",
        "account_type": "Savings",
        "consent_given": True,
    }, headers={"X-CSRF-Token": tok})
    assert res2.get_json()["banking"]["basic_format_status"] == "format_valid"

    tout = client.post(f"/api/applications/{app_id}/banking/verify-external",
                       json={"consent_given": True, "simulate_outcome": "timeout"}, headers={"X-CSRF-Token": tok})
    assert tout.get_json()["result"]["status"] == "Verification Failed"
    assert tout.get_json()["result"]["is_simulated_mode"] is True


def test_06_payments_idempotency_success_failure_and_webhook(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id
        free_svc_id = Service.query.filter_by(code="income_certificate").first().id

    free_app = client.post("/api/applications", json={"service_id": free_svc_id, "form_data": {}}, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]
    assert client.post(f"/api/applications/{free_app}/payments/initiate", json={}, headers={"X-CSRF-Token": tok}).status_code == 400

    app_id = client.post("/api/applications", json={"service_id": svc_id, "form_data": {}}, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]
    # Idempotency check
    p1 = client.post(f"/api/applications/{app_id}/payments/initiate", json={"idempotency_key": "IDEMP-1"}, headers={"X-CSRF-Token": tok}).get_json()
    p2 = client.post(f"/api/applications/{app_id}/payments/initiate", json={"idempotency_key": "IDEMP-1"}, headers={"X-CSRF-Token": tok}).get_json()
    assert p1["transaction"]["id"] == p2["transaction"]["id"]
    assert p2.get("idempotent_replay") is True

    # Simulate failure
    fail = client.post(f"/api/applications/{app_id}/payments/verify",
                       json={"razorpay_order_id": p1["checkout"]["order_id"], "outcome": "failed"}, headers={"X-CSRF-Token": tok})
    assert fail.get_json()["transaction"]["status"] == "failed"

    # New order + simulated success
    p3 = client.post(f"/api/applications/{app_id}/payments/initiate", json={"idempotency_key": "IDEMP-2"}, headers={"X-CSRF-Token": tok}).get_json()
    paid = client.post(f"/api/applications/{app_id}/payments/verify",
                       json={"razorpay_order_id": p3["checkout"]["order_id"], "outcome": "paid"}, headers={"X-CSRF-Token": tok})
    assert paid.get_json()["transaction"]["status"] == "paid"

    # Webhook without valid signature must be rejected
    bad_wh = client.post("/api/webhooks/razorpay", data=b"{}", headers={"X-Razorpay-Signature": "invalid"})
    assert bad_wh.status_code == 400


def test_07_duplicate_application_detection(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="income_certificate").first().id
    payload = {"full_name": "Rajesh Kumar", "date_of_birth": "2004-06-15", "phone": "9876543210", "email": "rajesh@example.in"}
    client.post("/api/applications", json={"service_id": svc_id, "form_data": payload}, headers={"X-CSRF-Token": tok})
    a2 = client.post("/api/applications", json={"service_id": svc_id, "form_data": payload}, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]
    vres = client.post(f"/api/applications/{a2}/validate", headers={"X-CSRF-Token": tok})
    codes = {i["rule_code"] for i in vres.get_json()["run"]["issues"]}
    assert "DUP_APPLICATION_MATCH" in codes


def test_08_rbac_isolation_and_language_switch(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id
    app_id = client.post("/api/applications", json={"service_id": svc_id, "form_data": {"full_name": "Rajesh"}}, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]

    # Language switch to Hindi & Telugu
    assert client.post("/api/language", json={"lang": "hi"}, headers={"X-CSRF-Token": tok}).status_code == 200
    assert client.post("/api/language", json={"lang": "te"}, headers={"X-CSRF-Token": tok}).status_code == 200
    # Verify form data preserved
    assert client.get(f"/api/applications/{app_id}").get_json()["application"]["form_data"]["full_name"] == "Rajesh"

    # Citizen cannot hit admin or officer APIs
    assert client.get("/api/admin/overview").status_code == 403
    assert client.get("/api/officer/dashboard").status_code == 403

    # Other citizen cannot read Rajesh's application
    _login(client, "cit2@test.in", "Citizen@123")
    assert client.get(f"/api/applications/{app_id}").status_code == 403

    # Unassigned officer cannot read Rajesh's application
    _login(client, "off2@test.in", "Officer@123")
    assert client.get(f"/api/officer/applications/{app_id}").status_code == 403


def test_09_admin_rule_simulator_and_officer_decision(app, client):
    tok = _login(client, "cit@test.in", "Citizen@123")
    with app.app_context():
        svc_id = Service.query.filter_by(code="scholarship").first().id
    app_id = client.post("/api/applications", json={"service_id": svc_id, "form_data": {"full_name": "Rajesh Kumar"}}, headers={"X-CSRF-Token": tok}).get_json()["application"]["id"]

    # Submission requires explicit acknowledgement
    assert client.post(f"/api/applications/{app_id}/submit", json={"acknowledge_validation": False}, headers={"X-CSRF-Token": tok}).status_code == 400
    assert client.post(f"/api/applications/{app_id}/submit", json={"acknowledge_validation": True}, headers={"X-CSRF-Token": tok}).status_code == 200

    # PDF validation report downloads cleanly
    pdf_resp = client.get(f"/api/applications/{app_id}/report.pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.data.startswith(b"%PDF-")

    # Officer decides
    otok = _login(client, "off@test.in", "Officer@123")
    dec = client.post(f"/api/officer/applications/{app_id}/decision",
                      json={"status": "info_requested", "remarks": "Please attach current income certificate."},
                      headers={"X-CSRF-Token": otok})
    assert dec.status_code == 200
    assert dec.get_json()["application"]["status"] == "info_requested"

    # Admin rule simulator
    atok = _login(client, "adm@test.in", "Admin@123")
    sim = client.post("/api/admin/rules/simulate", json={
        "service_id": svc_id,
        "sample_form": {"full_name": "Test User", "pin_code": "110001"},
        "candidate_rule": {"rule_code": "TEST_HYD", "field_name": "pin_code", "rule_type": "regex", "params": {"pattern": r"^500\d{3}$"}, "severity": "warning", "message_en": "PIN must start with 500."},
    }, headers={"X-CSRF-Token": atok})
    assert sim.status_code == 200
    assert sim.get_json()["candidate_rule_triggered"] is True


def test_10_synthetic_benchmark_precision_recall_f1(app):
    """Evaluate rule+AI form validator on labelled synthetic dataset (does NOT claim real-world accuracy)."""
    ds_path = Path(__file__).parent / "benchmark_dataset.json"
    dataset = json.loads(ds_path.read_text(encoding="utf-8"))
    tp = fp = fn = tn = 0
    with app.app_context():
        svc = Service.query.filter_by(code="scholarship").first()
        for row in dataset:
            issues = evaluate_payload_against_rules(svc, row["form_data"])
            predicted = len(issues) > 0
            expected = row["expected_issue"]
            if expected and predicted:
                tp += 1
            elif not expected and predicted:
                fp += 1
            elif expected and not predicted:
                fn += 1
            else:
                tn += 1
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)
    fpr = fp / max(fp + tn, 1)
    print(f"\nSynthetic Benchmark (n={len(dataset)}): TP={tp} FP={fp} FN={fn} TN={tn} | P={precision:.2f} R={recall:.2f} F1={f1:.2f} FPR={fpr:.2f}")
    assert precision == 1.0
    assert recall == 1.0
    assert f1 == 1.0
    assert fpr == 0.0
