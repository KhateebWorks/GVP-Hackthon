"""Razorpay Webhook Endpoint with strict HMAC-SHA256 signature verification and idempotency."""
import json
from flask import Blueprint, jsonify, request
from sevasetu import db
from sevasetu.audit import log_audit
from sevasetu.models import PaymentTransaction
from sevasetu.payments.razorpay_service import verify_webhook_signature

webhook_bp = Blueprint("webhook", __name__)


@webhook_bp.route("/api/webhooks/razorpay", methods=["POST"])
def razorpay_webhook():
    raw_body = request.get_data() or b""
    sig = request.headers.get("X-Razorpay-Signature", "")
    if not verify_webhook_signature(raw_body, sig):
        return jsonify({"error": "Invalid webhook signature."}), 400

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return jsonify({"error": "Invalid JSON payload."}), 400

    event = payload.get("event", "")
    payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = payment_entity.get("order_id")
    payment_id = payment_entity.get("id")

    if not order_id:
        return jsonify({"ok": True, "ignored": True})

    tx = PaymentTransaction.query.filter_by(razorpay_order_id=order_id).first()
    if not tx:
        return jsonify({"ok": True, "ignored": "unknown_order"})

    # Idempotent update
    if event in ("payment.captured", "order.paid") and tx.status != "paid":
        tx.status = "paid"
        tx.razorpay_payment_id = payment_id or tx.razorpay_payment_id
        tx.webhook_verified = True
        log_audit("payment_webhook_paid", entity_type="payment", entity_id=tx.id,
                  application=tx.application, details={"event": event, "payment_id": payment_id})
        db.session.commit()
    elif event == "payment.failed" and tx.status not in ("paid", "failed"):
        tx.status = "failed"
        tx.failure_reason = payment_entity.get("error_description", "Payment failed via webhook.")
        tx.webhook_verified = True
        log_audit("payment_webhook_failed", entity_type="payment", entity_id=tx.id,
                  application=tx.application, details={"event": event})
        db.session.commit()
    elif event == "refund.processed":
        tx.status = "refunded"
        tx.webhook_verified = True
        log_audit("payment_webhook_refunded", entity_type="payment", entity_id=tx.id,
                  application=tx.application, details={"event": event})
        db.session.commit()

    return jsonify({"ok": True, "status": tx.status})
