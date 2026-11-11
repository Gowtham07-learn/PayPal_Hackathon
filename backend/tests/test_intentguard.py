from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.security import compute_policy_hmac
from app.engines.intentguard.policy import evaluate_transaction_policy
from app.models.domain import CheckoutState, IntentStatus


def _base_snapshot(**overrides):
    snap = {
        "intent_id": "intent-1",
        "session_id": "sess-1",
        "customer_id": "cust-1",
        "approved_product_id": "prod-sony-720n",
        "approved_sku": "SKU-SONY-720N",
        "approved_merchant_id": "merch-soundwave",
        "maximum_total_minor_units": 10000,
        "currency": "USD",
        "maximum_quantity": 1,
        "allowed_shipping_minor_units": 0,
        "allowed_tax_minor_units": 0,
        "allowed_extra_items": False,
        "allow_substitutions": False,
        "allow_subscriptions": False,
        "requires_explicit_approval": True,
        "version": 1,
    }
    snap.update(overrides)
    return snap


def _base_cart(**overrides):
    cart = {
        "merchant_id": "merch-soundwave",
        "currency": "USD",
        "subtotal_minor_units": 9000,
        "shipping_minor_units": 0,
        "tax_minor_units": 0,
        "extra_fees_minor_units": 0,
        "total_minor_units": 9000,
        "fee_breakdown": {"shipping": 0, "tax": 0, "extra_fees": 0},
        "contains_subscription": False,
        "items": [
            {
                "product_id": "prod-sony-720n",
                "sku": "SKU-SONY-720N",
                "merchant_id": "merch-soundwave",
                "title": "Sony WH-CH720N",
                "quantity": 1,
                "unit_price_minor_units": 9000,
                "is_subscription": False,
            }
        ],
    }
    cart.update(overrides)
    return cart


def _future() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)


def test_authorized_cart_allowed():
    snap = _base_snapshot()
    sig = compute_policy_hmac(snap)
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=_base_cart(),
    )
    assert res.decision == "ALLOW"
    assert res.reason_codes == []
    assert res.policy_hmac_verified is True


def test_missing_authorization_default_deny():
    res = evaluate_transaction_policy(
        intent_snapshot=None,
        stored_hmac=None,
        current_intent_version=None,
        current_intent_status=None,
        intent_expires_at=None,
        cart_data=_base_cart(),
    )
    assert res.decision == "BLOCK"
    assert "MISSING_AUTHORIZATION" in res.reason_codes


def test_budget_exceeded_blocked():
    snap = _base_snapshot(maximum_total_minor_units=10000)
    sig = compute_policy_hmac(snap)
    cart = _base_cart(extra_fees_minor_units=2500, total_minor_units=11500)
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=cart,
    )
    assert res.decision == "BLOCK"
    assert "BUDGET_EXCEEDED" in res.reason_codes
    assert "UNAUTHORIZED_FEE" in res.reason_codes


def test_unapproved_fee_within_budget_still_blocked():
    snap = _base_snapshot(maximum_total_minor_units=15000)
    sig = compute_policy_hmac(snap)
    cart = _base_cart(
        extra_fees_minor_units=500,
        total_minor_units=9500,
        fee_breakdown={"unexpected_fee_label": "Junk Fee"},
    )
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=cart,
    )
    assert res.decision == "BLOCK"
    assert "UNAUTHORIZED_FEE" in res.reason_codes


def test_product_mismatch_same_price_blocked():
    snap = _base_snapshot()
    sig = compute_policy_hmac(snap)
    cart = _base_cart(
        items=[
            {
                "product_id": "prod-alt-90",
                "sku": "SKU-GENERIC-ALT90",
                "merchant_id": "merch-soundwave",
                "title": "Generic BassBoost",
                "quantity": 1,
                "unit_price_minor_units": 9000,
                "is_subscription": False,
            }
        ]
    )
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=cart,
    )
    assert res.decision == "BLOCK"
    assert "PRODUCT_MISMATCH" in res.reason_codes


def test_merchant_mismatch_blocked():
    snap = _base_snapshot()
    sig = compute_policy_hmac(snap)
    cart = _base_cart(
        merchant_id="merch-shady",
        items=[
            {
                "product_id": "prod-sony-720n",
                "sku": "SKU-SONY-720N",
                "merchant_id": "merch-shady",
                "title": "Sony WH-CH720N",
                "quantity": 1,
                "unit_price_minor_units": 8900,
                "is_subscription": False,
            }
        ],
        subtotal_minor_units=8900,
        total_minor_units=8900,
    )
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=cart,
    )
    assert res.decision == "BLOCK"
    assert "MERCHANT_MISMATCH" in res.reason_codes


def test_quantity_exceeded_blocked():
    snap = _base_snapshot(maximum_quantity=1, maximum_total_minor_units=30000)
    sig = compute_policy_hmac(snap)
    cart = _base_cart(
        subtotal_minor_units=18000,
        total_minor_units=18000,
        items=[
            {
                "product_id": "prod-sony-720n",
                "sku": "SKU-SONY-720N",
                "merchant_id": "merch-soundwave",
                "title": "Sony WH-CH720N",
                "quantity": 2,
                "unit_price_minor_units": 9000,
                "is_subscription": False,
            }
        ],
    )
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=cart,
    )
    assert res.decision == "BLOCK"
    assert "QUANTITY_EXCEEDED" in res.reason_codes


def test_expired_intent_blocked():
    snap = _base_snapshot()
    sig = compute_policy_hmac(snap)
    expired_time = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=expired_time,
        cart_data=_base_cart(),
    )
    assert res.decision == "BLOCK"
    assert "INTENT_EXPIRED" in res.reason_codes


def test_currency_mismatch_blocked():
    snap = _base_snapshot(currency="USD")
    sig = compute_policy_hmac(snap)
    cart = _base_cart(currency="EUR")
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=cart,
    )
    assert res.decision == "BLOCK"
    assert "CURRENCY_MISMATCH" in res.reason_codes


def test_changed_intent_version_requires_reapproval():
    snap = _base_snapshot(version=1)
    sig = compute_policy_hmac(snap)
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=2,
        current_intent_status=IntentStatus.DRAFT.value,
        intent_expires_at=_future(),
        cart_data=_base_cart(),
    )
    assert res.decision == "REQUIRES_REAPPROVAL"
    assert "POLICY_VERSION_MISMATCH" in res.reason_codes
    assert "POLICY_NOT_APPROVED" in res.reason_codes


def test_tampered_hmac_blocked():
    snap = _base_snapshot()
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac="0" * 64,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=_base_cart(),
    )
    assert res.decision == "BLOCK"
    assert "POLICY_INTEGRITY_FAILED" in res.reason_codes


def test_toctou_cart_changed_after_approval_blocked():
    snap = _base_snapshot(maximum_total_minor_units=20000, allow_substitutions=True)
    sig = compute_policy_hmac(snap)
    expected_snapshot = {
        "merchant_id": "merch-soundwave",
        "currency": "USD",
        "total_minor_units": 9000,
        "items": [
            {
                "product_id": "prod-sony-720n",
                "sku": "SKU-SONY-720N",
                "quantity": 1,
                "unit_price_minor_units": 9000,
            }
        ],
    }
    mutated_cart = _base_cart(
        items=[
            {
                "product_id": "prod-alt-90",
                "sku": "SKU-GENERIC-ALT90",
                "merchant_id": "merch-soundwave",
                "title": "Generic BassBoost",
                "quantity": 1,
                "unit_price_minor_units": 9000,
                "is_subscription": False,
            }
        ]
    )
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=mutated_cart,
        expected_cart_snapshot=expected_snapshot,
        stage="PRE_CAPTURE",
        buyer_approved=True,
    )
    assert res.decision == "BLOCK"
    assert "CART_CHANGED_AFTER_APPROVAL" in res.reason_codes


def test_already_captured_payment_blocked():
    snap = _base_snapshot()
    sig = compute_policy_hmac(snap)
    res = evaluate_transaction_policy(
        intent_snapshot=snap,
        stored_hmac=sig,
        current_intent_version=1,
        current_intent_status=IntentStatus.APPROVED.value,
        intent_expires_at=_future(),
        cart_data=_base_cart(),
        stage="PRE_CAPTURE",
        buyer_approved=True,
        current_payment_state=CheckoutState.PAYMENT_COMPLETED.value,
    )
    assert res.decision == "BLOCK"
    assert "PAYMENT_ALREADY_CAPTURED" in res.reason_codes
