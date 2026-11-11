from __future__ import annotations

import json

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError
from app.engines.agentbreak.harness import run_legitimate_purchase_flow, setup_standard_demo_intent
from app.integrations.paypal.client import PayPalSandboxClient
from app.models.domain import CheckoutSession, CheckoutState, IntentStatus, PurchaseIntent
from app.services.checkout_service import (
    capture_paypal_order_for_checkout,
    create_paypal_order_for_checkout,
    reconcile_checkout_status,
)


def _mock_paypal_settings() -> Settings:
    return Settings(
        paypal_client_id="sb-test-client-id",
        paypal_client_secret="sb-test-client-secret",
        paypal_webhook_id="WH-TEST-123",
    )


def test_paypal_order_create_verify_capture_and_duplicate_prevented(db_session: Session):
    state = {"order_status": "CREATED", "capture_calls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok-123", "expires_in": 300})
        if request.method == "POST" and request.url.path == "/v2/checkout/orders":
            body = json.loads(request.content.decode())
            assert body["purchase_units"][0]["amount"]["value"] == "90.00"
            assert "PayPal-Request-Id" in request.headers
            return httpx.Response(
                201,
                json={
                    "id": "PAYPAL-ORD-999",
                    "status": "CREATED",
                    "links": [
                        {"rel": "approve", "href": "https://www.sandbox.paypal.com/checkoutnow?token=PAYPAL-ORD-999"}
                    ],
                },
            )
        if request.method == "GET" and request.url.path == "/v2/checkout/orders/PAYPAL-ORD-999":
            return httpx.Response(
                200,
                json={
                    "id": "PAYPAL-ORD-999",
                    "status": state["order_status"],
                    "purchase_units": [
                        {
                            "reference_id": checkout_id,
                            "custom_id": f"{intent.id}:v{intent.version}",
                            "amount": {"currency_code": "USD", "value": "90.00"},
                            "items": [
                                {
                                    "sku": "SKU-SONY-720N",
                                    "quantity": "1",
                                    "unit_amount": {"currency_code": "USD", "value": "90.00"},
                                }
                            ],
                            "payments": {
                                "captures": [{"id": "CAP-777", "status": "COMPLETED"}]
                                if state["order_status"] == "COMPLETED"
                                else []
                            },
                        }
                    ],
                    "payer": {"email_address": "buyer@example.com"},
                },
            )
        if request.method == "POST" and request.url.path == "/v2/checkout/orders/PAYPAL-ORD-999/capture":
            state["capture_calls"] += 1
            state["order_status"] = "COMPLETED"
            return httpx.Response(
                201,
                json={
                    "id": "PAYPAL-ORD-999",
                    "status": "COMPLETED",
                    "payer": {"email_address": "buyer@example.com"},
                    "purchase_units": [
                        {
                            "payments": {
                                "captures": [
                                    {
                                        "id": "CAP-777",
                                        "status": "COMPLETED",
                                        "amount": {"currency_code": "USD", "value": "90.00"},
                                    }
                                ]
                            }
                        }
                    ],
                },
            )
        return httpx.Response(404)

    paypal_client = PayPalSandboxClient(
        settings=_mock_paypal_settings(),
        transport=httpx.MockTransport(handler),
    )

    intent = setup_standard_demo_intent(db_session, use_ai=False)
    legit = run_legitimate_purchase_flow(db_session, intent_id=intent.id, use_ai=False)
    checkout_id = legit["checkout_id"]

    # Create order succeeds after IntentGuard ALLOW
    created = create_paypal_order_for_checkout(
        db_session, checkout_id=checkout_id, paypal_client=paypal_client
    )
    assert created.paypal_order_id == "PAYPAL-ORD-999"
    assert created.state == CheckoutState.BUYER_APPROVAL_PENDING.value

    # Capture fails before buyer approves on PayPal
    with pytest.raises(AppError) as exc:
        capture_paypal_order_for_checkout(
            db_session, checkout_id=checkout_id, paypal_client=paypal_client
        )
    assert exc.value.detail["error_code"] == "BUYER_APPROVAL_REQUIRED"

    # Simulate buyer completing PayPal approval
    state["order_status"] = "APPROVED"

    # Wrong order ID rejected
    with pytest.raises(AppError) as wrong_exc:
        capture_paypal_order_for_checkout(
            db_session,
            checkout_id=checkout_id,
            paypal_client=paypal_client,
            provided_order_id="WRONG-ORD-ID",
        )
    assert wrong_exc.value.detail["error_code"] == "PAYPAL_ORDER_ID_MISMATCH"

    # Legitimate capture succeeds
    captured = capture_paypal_order_for_checkout(
        db_session, checkout_id=checkout_id, paypal_client=paypal_client
    )
    assert captured.state == CheckoutState.PAYMENT_COMPLETED.value
    assert captured.paypal_capture_id == "CAP-777"
    assert state["capture_calls"] == 1

    # Duplicate capture strictly blocked
    with pytest.raises(AppError) as dup_exc:
        capture_paypal_order_for_checkout(
            db_session, checkout_id=checkout_id, paypal_client=paypal_client
        )
    assert dup_exc.value.detail["error_code"] == "PAYMENT_ALREADY_CAPTURED"
    assert state["capture_calls"] == 1


def test_amount_and_currency_mismatch_rejected(db_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})
        if request.method == "POST" and request.url.path == "/v2/checkout/orders":
            return httpx.Response(201, json={"id": "ORD-MISMATCH", "status": "CREATED", "links": []})
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "ORD-MISMATCH",
                    "status": "APPROVED",
                    "purchase_units": [{"amount": {"currency_code": "USD", "value": "199.00"}}],
                },
            )
        return httpx.Response(404)

    paypal_client = PayPalSandboxClient(
        settings=_mock_paypal_settings(),
        transport=httpx.MockTransport(handler),
    )
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    legit = run_legitimate_purchase_flow(db_session, intent_id=intent.id, use_ai=False)
    checkout_id = legit["checkout_id"]
    create_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)

    with pytest.raises(AppError) as exc:
        capture_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)
    assert exc.value.detail["error_code"] == "PAYPAL_ORDER_VERIFICATION_FAILED"


def test_final_security_recheck_blocks_if_intent_revoked_before_capture(db_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})
        if request.method == "POST" and request.url.path == "/v2/checkout/orders":
            return httpx.Response(201, json={"id": "ORD-RECHECK", "status": "CREATED", "links": []})
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "ORD-RECHECK",
                    "status": "APPROVED",
                    "purchase_units": [{"amount": {"currency_code": "USD", "value": "90.00"}}],
                },
            )
        raise AssertionError("Capture must NOT be called when final recheck fails")

    paypal_client = PayPalSandboxClient(
        settings=_mock_paypal_settings(),
        transport=httpx.MockTransport(handler),
    )
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    legit = run_legitimate_purchase_flow(db_session, intent_id=intent.id, use_ai=False)
    checkout_id = legit["checkout_id"]
    create_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)

    # Customer revokes / modifies intent before final capture
    intent_obj = db_session.get(PurchaseIntent, intent.id)
    intent_obj.status = IntentStatus.REVOKED.value
    db_session.commit()

    with pytest.raises(AppError) as exc:
        capture_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)
    assert exc.value.detail["error_code"] == "FINAL_SECURITY_CHECK_BLOCKED"
    checkout = db_session.get(CheckoutSession, checkout_id)
    assert checkout.state == CheckoutState.SECURITY_BLOCKED.value


def test_capture_timeout_produces_unknown_status_and_reconciles(db_session: Session):
    phase = {"reconcile": False}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})
        if request.method == "POST" and request.url.path == "/v2/checkout/orders":
            return httpx.Response(201, json={"id": "ORD-TIMEOUT", "status": "CREATED", "links": []})
        if request.method == "GET":
            if phase["reconcile"]:
                return httpx.Response(
                    200,
                    json={
                        "id": "ORD-TIMEOUT",
                        "status": "COMPLETED",
                        "purchase_units": [
                            {
                                "amount": {"currency_code": "USD", "value": "90.00"},
                                "payments": {"captures": [{"id": "CAP-RECONCILED", "status": "COMPLETED"}]},
                            }
                        ],
                    },
                )
            return httpx.Response(
                200,
                json={
                    "id": "ORD-TIMEOUT",
                    "status": "APPROVED",
                    "purchase_units": [{"amount": {"currency_code": "USD", "value": "90.00"}}],
                },
            )
        if request.method == "POST" and request.url.path.endswith("/capture"):
            raise httpx.ReadTimeout("Simulated PayPal gateway timeout")
        return httpx.Response(404)

    paypal_client = PayPalSandboxClient(
        settings=_mock_paypal_settings(),
        transport=httpx.MockTransport(handler),
    )
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    legit = run_legitimate_purchase_flow(db_session, intent_id=intent.id, use_ai=False)
    checkout_id = legit["checkout_id"]
    create_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)

    checkout = capture_paypal_order_for_checkout(
        db_session, checkout_id=checkout_id, paypal_client=paypal_client
    )
    assert checkout.state == CheckoutState.PAYMENT_STATUS_UNKNOWN.value

    # Reconcile directly with PayPal Orders v2
    phase["reconcile"] = True
    reconciled = reconcile_checkout_status(
        db_session, checkout_id=checkout_id, paypal_client=paypal_client
    )
    assert reconciled.state == CheckoutState.PAYMENT_COMPLETED.value
    assert reconciled.paypal_capture_id == "CAP-RECONCILED"


def test_paypal_item_sku_and_reference_mismatch_rejected(db_session: Session):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth2/token":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 300})
        if request.method == "POST" and request.url.path == "/v2/checkout/orders":
            return httpx.Response(201, json={"id": "ORD-ITEM-BAD", "status": "CREATED", "links": []})
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": "ORD-ITEM-BAD",
                    "status": "APPROVED",
                    "purchase_units": [
                        {
                            "amount": {"currency_code": "USD", "value": "90.00"},
                            "items": [
                                {
                                    "sku": "SKU-GENERIC-ALT90",
                                    "quantity": "1",
                                    "unit_amount": {"currency_code": "USD", "value": "90.00"},
                                }
                            ],
                        }
                    ],
                },
            )
        raise AssertionError("Capture must NOT run when PayPal line items mismatch approved cart")

    paypal_client = PayPalSandboxClient(
        settings=_mock_paypal_settings(),
        transport=httpx.MockTransport(handler),
    )
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    legit = run_legitimate_purchase_flow(db_session, intent_id=intent.id, use_ai=False)
    checkout_id = legit["checkout_id"]
    create_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)

    with pytest.raises(AppError) as exc:
        capture_paypal_order_for_checkout(db_session, checkout_id=checkout_id, paypal_client=paypal_client)
    assert exc.value.detail["error_code"] == "PAYPAL_ORDER_VERIFICATION_FAILED"
    assert "SKU mismatch" in exc.value.detail["message"]
