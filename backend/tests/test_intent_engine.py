from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.engines.intent_engine import (
    approve_purchase_intent,
    create_purchase_intent,
    update_purchase_intent,
)
from app.models.domain import IntentStatus, utc_now
from app.schemas.intent import IntentApproveRequest, IntentCreateRequest, IntentUpdateRequest


def _issue_session(client: TestClient) -> dict[str, str]:
    res = client.post("/api/sessions")
    assert res.status_code == 201
    data = res.json()
    return {
        "X-Session-Id": data["session_id"],
        "X-Session-Token": data["session_token"],
    }


def test_intent_lifecycle_versioning_and_reapproval(db_session: Session):
    intent = create_purchase_intent(
        db_session,
        IntentCreateRequest(
            original_request="Buy Sony WH-CH720N headphones under $100",
            customer_id="cust-test",
            use_ai=False,
        ),
    )
    assert intent.status == IntentStatus.DRAFT.value
    assert intent.version == 1
    assert intent.policy_hmac is None
    assert intent.maximum_total_minor_units == 10000

    approved = approve_purchase_intent(
        db_session,
        intent.id,
        IntentApproveRequest(confirmed_policy_review=True),
    )
    assert approved.status == IntentStatus.APPROVED.value
    assert approved.policy_hmac is not None
    assert len(approved.approvals) == 1

    updated = update_purchase_intent(
        db_session,
        intent.id,
        IntentUpdateRequest(
            approved_product_id="prod-sony-720n",
            approved_sku="SKU-SONY-720N",
            approved_merchant_id="merch-soundwave",
            maximum_total_minor_units=12000,
            currency="USD",
            maximum_quantity=1,
        ),
    )
    assert updated.version == 2
    assert updated.status == IntentStatus.DRAFT.value
    assert updated.policy_hmac is None


def test_invalid_budget_and_currency_rejected(client: TestClient):
    headers = _issue_session(client)
    intent_res = client.post(
        "/api/intents",
        headers=headers,
        json={"original_request": "Buy headphones under $100", "use_ai": False},
    )
    assert intent_res.status_code == 201
    intent_id = intent_res.json()["id"]

    bad_budget = client.patch(
        f"/api/intents/{intent_id}",
        headers=headers,
        json={"maximum_total_minor_units": -50, "currency": "USD"},
    )
    assert bad_budget.status_code == 422

    bad_currency = client.patch(
        f"/api/intents/{intent_id}",
        headers=headers,
        json={"maximum_total_minor_units": 10000, "currency": "ZZZ"},
    )
    assert bad_currency.status_code == 422


def test_expired_intent_cannot_be_approved(db_session: Session):
    intent = create_purchase_intent(
        db_session,
        IntentCreateRequest(original_request="Buy headphones under $100", use_ai=False),
    )
    intent.expires_at = utc_now() - timedelta(minutes=5)
    db_session.commit()

    with pytest.raises(AppError) as exc_info:
        approve_purchase_intent(
            db_session,
            intent.id,
            IntentApproveRequest(confirmed_policy_review=True),
        )
    assert exc_info.value.detail["error_code"] == "INTENT_EXPIRED"


def test_ai_intent_extraction_grounds_missing_product_and_merchant_ids(db_session: Session, monkeypatch):
    from app.schemas.intent import ProposedPolicyDraft

    class PartialAIProvider:
        execution_mode = "LIVE_AI"
        provider_name = "gemini"

        def extract_purchase_intent(self, original_request, catalog_summary):
            return ProposedPolicyDraft(
                approved_product_id=None,
                approved_sku=None,
                approved_merchant_id=None,
                maximum_total_minor_units=10000,
                currency="USD",
                extraction_notes="Simulated sparse LLM response.",
            )

    monkeypatch.setattr("app.engines.intent_engine.get_ai_provider", lambda use_ai=True: PartialAIProvider())
    intent = create_purchase_intent(
        db_session,
        IntentCreateRequest(
            original_request="Buy Sony WH-CH720N headphones under $100 from SoundWave Official Audio",
            use_ai=True,
        ),
    )
    assert intent.approved_product_id == "prod-sony-720n"
    assert intent.approved_sku == "SKU-SONY-720N"
    assert intent.approved_merchant_id == "merch-soundwave"
    assert intent.ai_extraction_mode == "LIVE_AI"


def test_missing_or_forged_session_headers_rejected(client: TestClient):
    # Omitting headers must fail closed (401)
    no_auth = client.post(
        "/api/intents",
        json={"original_request": "Buy headphones under $100", "use_ai": False},
    )
    assert no_auth.status_code == 401
    assert no_auth.json()["detail"]["error_code"] == "UNAUTHENTICATED_SESSION"

    # Forged session token must fail closed (401)
    forged = client.post(
        "/api/intents",
        headers={"X-Session-Id": "demo-arena-session", "X-Session-Token": "forged-token"},
        json={"original_request": "Buy headphones under $100", "use_ai": False},
    )
    assert forged.status_code == 401
    assert forged.json()["detail"]["error_code"] == "INVALID_SESSION_TOKEN"

    # Demo reset without session must fail closed (401)
    unauth_reset = client.post("/api/demos/reset")
    assert unauth_reset.status_code == 401


def test_cross_session_intent_mutation_and_read_forbidden(client: TestClient):
    alice_headers = _issue_session(client)
    bob_headers = _issue_session(client)

    res = client.post(
        "/api/intents",
        headers=alice_headers,
        json={"original_request": "Buy headphones under $100", "use_ai": False},
    )
    assert res.status_code == 201
    intent_id = res.json()["id"]

    bob_read = client.get(f"/api/intents/{intent_id}", headers=bob_headers)
    assert bob_read.status_code == 403

    bob_approve = client.post(
        f"/api/intents/{intent_id}/approve",
        headers=bob_headers,
        json={"confirmed_policy_review": True},
    )
    assert bob_approve.status_code == 403
