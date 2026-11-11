from __future__ import annotations

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.integrations.paypal.client import PayPalSandboxClient
from app.services.checkout_service import process_paypal_webhook


def _signed_headers():
    return {
        "paypal-auth-algo": "SHA256withRSA",
        "paypal-cert-url": "https://api.sandbox.paypal.com/v1/notifications/certs/CERT-1",
        "paypal-transmission-id": "trans-123",
        "paypal-transmission-sig": "sig-abc",
        "paypal-transmission-time": "2026-11-11T10:00:00Z",
    }


def test_webhook_valid_signature_and_duplicate_idempotency(db_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})
        if request.url.path == "/v1/notifications/verify-webhook-signature":
            return httpx.Response(200, json={"verification_status": "SUCCESS"})
        return httpx.Response(404)

    client = PayPalSandboxClient(
        settings=Settings(
            paypal_client_id="sb-id",
            paypal_client_secret="sb-secret",
            paypal_webhook_id="WH-123",
        ),
        transport=httpx.MockTransport(handler),
    )
    payload = {
        "id": "WH-EVT-001",
        "event_type": "PAYMENT.CAPTURE.COMPLETED",
        "resource": {"id": "CAP-1"},
    }
    res1 = process_paypal_webhook(
        db_session, headers=_signed_headers(), payload=payload, paypal_client=client
    )
    assert res1["status"] == "PROCESSED"
    assert res1["signature_verified"] is True

    # Duplicate delivery is handled idempotently
    res2 = process_paypal_webhook(
        db_session, headers=_signed_headers(), payload=payload, paypal_client=client
    )
    assert res2["status"] == "DUPLICATE_IGNORED"


def test_webhook_invalid_signature_rejected(db_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})
        if request.url.path == "/v1/notifications/verify-webhook-signature":
            return httpx.Response(200, json={"verification_status": "FAILURE"})
        return httpx.Response(404)

    client = PayPalSandboxClient(
        settings=Settings(
            paypal_client_id="sb-id",
            paypal_client_secret="sb-secret",
            paypal_webhook_id="WH-123",
        ),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(AppError) as exc:
        process_paypal_webhook(
            db_session,
            headers=_signed_headers(),
            payload={"id": "WH-EVT-FORGED", "event_type": "PAYMENT.CAPTURE.COMPLETED"},
            paypal_client=client,
        )
    assert exc.value.detail["error_code"] == "INVALID_WEBHOOK_SIGNATURE"


def test_webhook_malformed_event_rejected(db_session: Session):
    client = PayPalSandboxClient(settings=Settings())
    with pytest.raises(AppError) as exc:
        process_paypal_webhook(
            db_session, headers={}, payload={"event_type": "ONLY"}, paypal_client=client
        )
    assert exc.value.detail["error_code"] == "MALFORMED_WEBHOOK"
