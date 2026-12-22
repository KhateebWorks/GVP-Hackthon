"""Modular External Bank Account Verification Provider Adapter.

Supports:
- Authorised sandbox REST endpoint (when BANK_VERIFY_MODE=sandbox and credentials are configured)
- Clearly labelled SIMULATED demonstration mode (never fabricates real provider approval!)
- Timeouts, failures, consent enforcement, and verification reference IDs
"""
import uuid
import requests
from flask import current_app
from sevasetu.validation.fuzzy import compare_names


def is_sandbox_configured() -> bool:
    return (
        current_app.config.get("BANK_VERIFY_MODE") == "sandbox"
        and bool(current_app.config.get("BANK_VERIFY_API_URL"))
        and bool(current_app.config.get("BANK_VERIFY_API_KEY"))
    )


def verify_bank_account_external(
    *,
    account_holder_name: str,
    account_number: str,
    ifsc_code: str,
    reference_name: str,
    consent_given: bool,
    simulate_outcome: str = "auto",
) -> dict:
    """Invoke authorised sandbox provider or clearly labelled simulated verifier.

    Separate verification statuses returned:
      - 'Verified by Authorised Provider' (only when REAL sandbox succeeds)
      - 'Information Matched' (simulated match — clearly flagged is_simulated_mode=True)
      - 'Verification Pending'
      - 'Verification Failed'
      - 'Manual Review Required'
    """
    ref_id = f"BNKVER-{uuid.uuid4().hex[:12].upper()}"

    if not consent_given:
        return {
            "ok": False,
            "is_simulated_mode": True,
            "provider_name": "Consent Gate",
            "reference_id": ref_id,
            "status": "Verification Pending",
            "name_match_score": None,
            "error_message": "Explicit applicant consent is required before sending banking verification requests.",
            "raw_response": {"consent_required": True},
        }

    # Real Authorised Sandbox Provider Path
    if is_sandbox_configured():
        url = current_app.config["BANK_VERIFY_API_URL"]
        api_key = current_app.config["BANK_VERIFY_API_KEY"]
        api_secret = current_app.config.get("BANK_VERIFY_API_SECRET", "")
        timeout = current_app.config.get("BANK_VERIFY_TIMEOUT_SECONDS", 8)
        try:
            resp = requests.post(
                url,
                json={
                    "reference_id": ref_id,
                    "account_number": account_number,
                    "ifsc": ifsc_code,
                    "account_holder_name": account_holder_name,
                },
                headers={
                    "X-API-Key": api_key,
                    "X-API-Secret": api_secret,
                    "Content-Type": "application/json",
                },
                timeout=timeout,
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {"raw": resp.text[:300]}
            if resp.status_code == 200 and data.get("verified") is True:
                provider_name = data.get("registered_name", account_holder_name)
                cmp = compare_names(reference_name, provider_name)
                status = "Verified by Authorised Provider" if cmp["score"] >= 0.80 else "Manual Review Required"
                return {
                    "ok": True,
                    "is_simulated_mode": False,
                    "provider_name": data.get("provider", "Authorised Sandbox Provider"),
                    "reference_id": data.get("provider_ref", ref_id),
                    "status": status,
                    "name_match_score": cmp["score"],
                    "error_message": None,
                    "raw_response": {
                        "mode": "sandbox",
                        "verified": True,
                        "name_match": cmp["match"],
                        "message": data.get("message", "Verified by authorised sandbox."),
                    },
                }
            return {
                "ok": False,
                "is_simulated_mode": False,
                "provider_name": data.get("provider", "Authorised Sandbox Provider"),
                "reference_id": ref_id,
                "status": "Verification Failed",
                "name_match_score": None,
                "error_message": data.get("message", f"Provider returned HTTP {resp.status_code}."),
                "raw_response": {"mode": "sandbox", "http_status": resp.status_code},
            }
        except requests.Timeout:
            return {
                "ok": False,
                "is_simulated_mode": False,
                "provider_name": "Authorised Sandbox Provider",
                "reference_id": ref_id,
                "status": "Verification Failed",
                "name_match_score": None,
                "error_message": "External bank verification provider timed out. Please retry or request manual review.",
                "raw_response": {"mode": "sandbox", "error": "timeout"},
            }
        except Exception as exc:
            return {
                "ok": False,
                "is_simulated_mode": False,
                "provider_name": "Authorised Sandbox Provider",
                "reference_id": ref_id,
                "status": "Verification Failed",
                "name_match_score": None,
                "error_message": f"Provider request failed: {exc}",
                "raw_response": {"mode": "sandbox", "error": "network_error"},
            }

    # Simulated Mode (clearly labelled — NEVER claims "Verified by Authorised Provider")
    if simulate_outcome == "timeout":
        return {
            "ok": False,
            "is_simulated_mode": True,
            "provider_name": "Simulated Demo Adapter",
            "reference_id": f"SIM-{ref_id}",
            "status": "Verification Failed",
            "name_match_score": None,
            "error_message": "SIMULATED TIMEOUT: External verification provider did not respond within timeout window.",
            "raw_response": {
                "simulated": True,
                "notice": "Simulated timeout for testing/demo. No real bank API was contacted.",
            },
        }
    if simulate_outcome == "fail":
        return {
            "ok": False,
            "is_simulated_mode": True,
            "provider_name": "Simulated Demo Adapter",
            "reference_id": f"SIM-{ref_id}",
            "status": "Verification Failed",
            "name_match_score": None,
            "error_message": "SIMULATED FAILURE: Account could not be matched with simulated directory.",
            "raw_response": {
                "simulated": True,
                "notice": "Simulated failure for testing/demo. No real bank API was contacted.",
            },
        }

    cmp = compare_names(reference_name, account_holder_name)
    if cmp["score"] >= 0.85:
        status = "Information Matched"
        note = "SIMULATED MODE: Credentials not configured. Basic syntax and name matching succeeded locally; this is NOT verified by an authorised bank provider."
    else:
        status = "Manual Review Required"
        note = "SIMULATED MODE: Name differs between applicant and bank holder; flagged for manual officer review."

    return {
        "ok": True,
        "is_simulated_mode": True,
        "provider_name": "Simulated Demo Adapter (No External Credentials)",
        "reference_id": f"SIM-{ref_id}",
        "status": status,
        "name_match_score": cmp["score"],
        "error_message": None,
        "raw_response": {
            "simulated": True,
            "name_match": cmp["match"],
            "name_match_score": cmp["score"],
            "notice": note,
        },
    }
