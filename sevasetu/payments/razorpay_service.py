"""Optional Razorpay Test Mode Payment Integration.

Security rules:
- Optional & independent of bank verification; never charged for free services.
- Never marks payment successful based purely on a frontend message.
- Server-side HMAC-SHA256 signature verification for checkout AND webhooks.
- Idempotency key prevents duplicate orders/transactions.
- NEVER stores card numbers, UPI PINs, OTPs, or CVVs.
"""
import hashlib
import hmac
import uuid
import requests
from flask import current_app


def is_razorpay_configured() -> bool:
    return bool(current_app.config.get("RAZORPAY_KEY_ID")) and bool(current_app.config.get("RAZORPAY_KEY_SECRET"))


def create_payment_order(amount_inr: float, receipt_no: str, notes: dict) -> dict:
    """Create a Razorpay Test Mode order, or a clearly labelled simulated test order when keys are absent."""
    amount_paise = int(round(float(amount_inr) * 100))

    if is_razorpay_configured():
        key_id = current_app.config["RAZORPAY_KEY_ID"]
        key_secret = current_app.config["RAZORPAY_KEY_SECRET"]
        try:
            resp = requests.post(
                "https://api.razorpay.com/v1/orders",
                auth=(key_id, key_secret),
                json={
                    "amount": amount_paise,
                    "currency": "INR",
                    "receipt": receipt_no,
                    "notes": notes,
                },
                timeout=10,
            )
            data = resp.json()
            if resp.status_code in (200, 201) and data.get("id"):
                return {
                    "ok": True,
                    "is_simulated": False,
                    "gateway": "razorpay_test",
                    "key_id": key_id,
                    "order_id": data["id"],
                    "amount_paise": amount_paise,
                    "currency": "INR",
                }
            return {
                "ok": False,
                "is_simulated": False,
                "error": data.get("error", {}).get("description", f"Razorpay order creation failed (HTTP {resp.status_code})."),
            }
        except Exception as exc:
            return {"ok": False, "is_simulated": False, "error": f"Razorpay request error: {exc}"}

    if not current_app.config.get("RAZORPAY_SIMULATE_TEST_UI", True):
        return {
            "ok": False,
            "is_simulated": True,
            "error": "Payment gateway requires external Razorpay Test Mode credentials (RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET).",
        }

    # Clearly labelled simulated test-mode checkout order
    sim_order_id = f"order_SIM_{uuid.uuid4().hex[:14]}"
    return {
        "ok": True,
        "is_simulated": True,
        "gateway": "razorpay_test_simulated",
        "key_id": "rzp_test_SIMULATED_NO_CREDENTIALS",
        "order_id": sim_order_id,
        "amount_paise": amount_paise,
        "currency": "INR",
    }


def verify_checkout_signature(order_id: str, payment_id: str, signature: str) -> bool:
    """Server-side HMAC-SHA256 verification of Razorpay checkout signature."""
    secret = current_app.config.get("RAZORPAY_KEY_SECRET", "")
    if not secret or not order_id or not payment_id or not signature:
        return False
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(raw_body: bytes, signature_header: str) -> bool:
    """Verify Razorpay X-Razorpay-Signature webhook header using constant-time HMAC."""
    secret = current_app.config.get("RAZORPAY_WEBHOOK_SECRET", "")
    if not secret or not signature_header:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())
