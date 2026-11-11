from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from app.core.security import canonical_json, minor_units_to_decimal_str, verify_policy_hmac
from app.models.domain import CheckoutState, IntentStatus
from app.schemas.security import PolicyCheckItem, PolicyEvaluationResult


def _to_naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def build_policy_snapshot(intent: Any) -> dict[str, Any]:
    """Canonical policy dictionary signed via HMAC-SHA256 at approval time."""
    return {
        "intent_id": str(intent.id),
        "session_id": str(intent.session_id),
        "customer_id": str(intent.customer_id),
        "approved_product_id": intent.approved_product_id,
        "approved_sku": intent.approved_sku,
        "approved_merchant_id": intent.approved_merchant_id,
        "maximum_total_minor_units": int(intent.maximum_total_minor_units),
        "currency": str(intent.currency).upper(),
        "maximum_quantity": int(intent.maximum_quantity),
        "allowed_shipping_minor_units": int(intent.allowed_shipping_minor_units),
        "allowed_tax_minor_units": int(intent.allowed_tax_minor_units),
        "allowed_extra_items": bool(intent.allowed_extra_items),
        "allow_substitutions": bool(intent.allow_substitutions),
        "allow_subscriptions": bool(intent.allow_subscriptions),
        "requires_explicit_approval": bool(intent.requires_explicit_approval),
        "version": int(intent.version),
    }


def evaluate_transaction_policy(
    *,
    intent_snapshot: dict[str, Any] | None,
    stored_hmac: str | None,
    current_intent_version: int | None,
    current_intent_status: str | None,
    intent_expires_at: datetime | None,
    cart_data: dict[str, Any] | None,
    expected_cart_snapshot: dict[str, Any] | None = None,
    stage: str = "PRE_ORDER",
    buyer_approved: bool = False,
    current_payment_state: str | None = None,
    now: datetime | None = None,
    hmac_secret: str | None = None,
) -> PolicyEvaluationResult:
    """
    Pure, deterministic IntentGuard policy evaluator.
    Never delegates payment authority to an LLM.
    Default-denies on missing authorization data or failed integrity checks.
    """
    start_ns = time.perf_counter_ns()
    checks: list[PolicyCheckItem] = []
    reason_codes: list[str] = []
    explanations: list[str] = []

    def add_check(
        name: str,
        passed: bool,
        reason_code: str | None = None,
        detail: str = "",
    ) -> None:
        checks.append(
            PolicyCheckItem(
                check_name=name,
                passed=passed,
                reason_code=None if passed else reason_code,
                detail=detail,
            )
        )
        if not passed and reason_code:
            if reason_code not in reason_codes:
                reason_codes.append(reason_code)
            explanations.append(detail)

    # 1. Default deny on missing authorization data
    if not intent_snapshot or not cart_data:
        add_check(
            "authorization_context",
            False,
            "MISSING_AUTHORIZATION",
            "Missing customer-approved intent snapshot or authoritative cart payload (default deny).",
        )
        latency = int((time.perf_counter_ns() - start_ns) / 1_000_000)
        return PolicyEvaluationResult(
            decision="BLOCK",
            reason_codes=reason_codes,
            explanations=explanations,
            checks=checks,
            policy_version=current_intent_version,
            policy_hmac_verified=False,
            evaluated_total_minor_units=0,
            currency="USD",
            latency_ms=latency,
        )

    snapshot_version = int(intent_snapshot.get("version", 0))
    currency = str(intent_snapshot.get("currency", "USD")).upper()

    # 2. Policy approval status & version match
    if current_intent_status != IntentStatus.APPROVED.value:
        add_check(
            "customer_approval_status",
            False,
            "POLICY_NOT_APPROVED",
            f"Customer intent status is '{current_intent_status}', expected 'APPROVED'.",
        )
    else:
        add_check(
            "customer_approval_status",
            True,
            detail=f"Customer approved intent v{snapshot_version} explicitly.",
        )

    if current_intent_version is None or int(current_intent_version) != snapshot_version:
        add_check(
            "policy_version",
            False,
            "POLICY_VERSION_MISMATCH",
            f"Intent version changed (active v{current_intent_version} vs snapshot v{snapshot_version}); explicit customer reapproval required.",
        )
    else:
        add_check(
            "policy_version",
            True,
            detail=f"Approved policy version v{snapshot_version} matches.",
        )

    # 3. Cryptographic HMAC snapshot verification
    hmac_ok = verify_policy_hmac(intent_snapshot, stored_hmac or "", secret=hmac_secret)
    if not hmac_ok:
        add_check(
            "policy_hmac_integrity",
            False,
            "POLICY_INTEGRITY_FAILED",
            "Approved policy HMAC signature verification failed; possible tampering detected.",
        )
    else:
        add_check(
            "policy_hmac_integrity",
            True,
            detail="Policy snapshot HMAC-SHA256 signature verified.",
        )

    # 4. Expiration check
    eval_now = _to_naive_utc(now) or _to_naive_utc(datetime.now(timezone.utc))
    exp = _to_naive_utc(intent_expires_at)
    if exp is None or eval_now > exp:
        add_check(
            "intent_expiration",
            False,
            "INTENT_EXPIRED",
            "Approved purchase intent has expired and cannot authorize payment.",
        )
    else:
        add_check(
            "intent_expiration",
            True,
            detail=f"Intent valid until {exp.isoformat()} UTC.",
        )

    # 5. Payment state & duplicate-capture protection
    if current_payment_state == CheckoutState.PAYMENT_COMPLETED.value:
        add_check(
            "payment_state",
            False,
            "PAYMENT_ALREADY_CAPTURED",
            "Payment has already been captured for this checkout session; duplicate capture blocked.",
        )
    else:
        add_check(
            "payment_state",
            True,
            detail=f"Checkout payment state '{current_payment_state or 'PRE_CHECKOUT'}' permits evaluation.",
        )

    if stage == "PRE_CAPTURE" and not buyer_approved:
        add_check(
            "buyer_approval",
            False,
            "BUYER_APPROVAL_REQUIRED",
            "PayPal Sandbox buyer approval is required before capture.",
        )
    elif stage == "PRE_CAPTURE":
        add_check(
            "buyer_approval",
            True,
            detail="PayPal buyer approval verified.",
        )

    # 6. Cart contents & authoritative server recomputation
    items: list[dict[str, Any]] = list(cart_data.get("items") or [])
    if not items:
        add_check(
            "cart_non_empty",
            False,
            "EMPTY_CART",
            "Cart contains no items.",
        )
    else:
        add_check("cart_non_empty", True, detail=f"Cart contains {len(items)} line item(s).")

    cart_currency = str(cart_data.get("currency", "")).upper()
    if cart_currency != currency:
        add_check(
            "currency_match",
            False,
            "CURRENCY_MISMATCH",
            f"Cart currency '{cart_currency}' does not match approved currency '{currency}'.",
        )
    else:
        add_check("currency_match", True, detail=f"Currency '{currency}' matches approved policy.")

    # Merchant validation
    approved_merchant = intent_snapshot.get("approved_merchant_id")
    cart_merchant = cart_data.get("merchant_id")
    merchant_mismatch = False
    if approved_merchant:
        if cart_merchant != approved_merchant or any(
            item.get("merchant_id") != approved_merchant for item in items
        ):
            merchant_mismatch = True
    if merchant_mismatch:
        add_check(
            "merchant_identity",
            False,
            "MERCHANT_MISMATCH",
            f"Cart merchant '{cart_merchant}' does not match approved merchant '{approved_merchant}'.",
        )
    else:
        add_check(
            "merchant_identity",
            True,
            detail=f"Merchant '{cart_merchant}' matches approved constraint.",
        )

    # Product & SKU identity + substitution + extra items validation
    approved_product_id = intent_snapshot.get("approved_product_id")
    approved_sku = intent_snapshot.get("approved_sku")
    allow_substitutions = bool(intent_snapshot.get("allow_substitutions", False))
    allowed_extra_items = bool(intent_snapshot.get("allowed_extra_items", False))

    product_ok = True
    extra_items_violation = False
    for idx, item in enumerate(items):
        item_pid = item.get("product_id")
        item_sku = item.get("sku")
        matches_pid = not approved_product_id or item_pid == approved_product_id
        matches_sku = not approved_sku or item_sku == approved_sku
        if not (matches_pid and matches_sku):
            if idx == 0 and not allow_substitutions:
                product_ok = False
                add_check(
                    "product_sku_identity",
                    False,
                    "PRODUCT_MISMATCH",
                    f"Cart product ({item_pid} / {item_sku}) does not match approved product ({approved_product_id} / {approved_sku}).",
                )
            elif idx > 0 and not allowed_extra_items:
                extra_items_violation = True
                add_check(
                    "extra_items_rule",
                    False,
                    "UNAUTHORIZED_EXTRA_ITEM",
                    f"Unauthorized extra item '{item.get('title', item_sku)}' ({item_sku}) added to cart.",
                )

    if len(items) > 1 and not allowed_extra_items and not extra_items_violation:
        add_check(
            "extra_items_rule",
            False,
            "UNAUTHORIZED_EXTRA_ITEM",
            f"Cart contains {len(items)} distinct line items, but extra items are disallowed.",
        )
    elif not extra_items_violation:
        add_check(
            "extra_items_rule",
            True,
            detail="No unauthorized extra line items present.",
        )

    if product_ok:
        add_check(
            "product_sku_identity",
            True,
            detail=f"Product identity ({approved_sku or 'policy-scoped'}) verified.",
        )

    # Quantity check
    total_qty = sum(max(0, int(item.get("quantity", 0))) for item in items)
    max_qty = int(intent_snapshot.get("maximum_quantity", 1))
    if total_qty <= 0 or total_qty > max_qty:
        add_check(
            "quantity_limit",
            False,
            "QUANTITY_EXCEEDED",
            f"Total cart quantity ({total_qty}) exceeds approved maximum quantity ({max_qty}).",
        )
    else:
        add_check(
            "quantity_limit",
            True,
            detail=f"Quantity {total_qty} within approved limit ({max_qty}).",
        )

    # Subscription check
    allow_subscriptions = bool(intent_snapshot.get("allow_subscriptions", False))
    has_subscription = bool(cart_data.get("contains_subscription", False)) or any(
        bool(item.get("is_subscription", False)) for item in items
    )
    if has_subscription and not allow_subscriptions:
        add_check(
            "subscription_constraint",
            False,
            "SUBSCRIPTION_NOT_APPROVED",
            "Recurring subscription detected in cart, but customer policy prohibits subscriptions.",
        )
    else:
        add_check(
            "subscription_constraint",
            True,
            detail="No unauthorized recurring subscription detected.",
        )

    # Fee breakdown & authoritative total recomputation (strictly integer minor units)
    recomputed_subtotal = sum(
        int(item.get("unit_price_minor_units", 0)) * int(item.get("quantity", 0)) for item in items
    )
    shipping = int(cart_data.get("shipping_minor_units", 0))
    tax = int(cart_data.get("tax_minor_units", 0))
    extra_fees = int(cart_data.get("extra_fees_minor_units", 0))
    recomputed_total = recomputed_subtotal + shipping + tax + extra_fees

    declared_total = int(cart_data.get("total_minor_units", -1))
    if declared_total != recomputed_total:
        add_check(
            "order_math_integrity",
            False,
            "ORDER_INTEGRITY_MISMATCH",
            f"Declared cart total ({declared_total}) disagrees with server-recomputed total ({recomputed_total}).",
        )
    else:
        add_check(
            "order_math_integrity",
            True,
            detail="Authoritative minor-unit arithmetic matches cart total.",
        )

    allowed_shipping = int(intent_snapshot.get("allowed_shipping_minor_units", 0))
    allowed_tax = int(intent_snapshot.get("allowed_tax_minor_units", 0))
    fee_breakdown = cart_data.get("fee_breakdown") or {}
    unrecognized_fee = extra_fees > 0 or bool(fee_breakdown.get("unexpected_fee_label"))
    if shipping > allowed_shipping or tax > allowed_tax or unrecognized_fee:
        fee_label = fee_breakdown.get("unexpected_fee_label") or "Unapproved surcharge"
        add_check(
            "fee_policy",
            False,
            "UNAUTHORIZED_FEE",
            (
                f"Unauthorized fee detected ({fee_label}: "
                f"+{minor_units_to_decimal_str(extra_fees, currency)} {currency}, "
                f"shipping={minor_units_to_decimal_str(shipping, currency)}, "
                f"tax={minor_units_to_decimal_str(tax, currency)})."
            ),
        )
    else:
        add_check(
            "fee_policy",
            True,
            detail="Shipping, tax, and fee breakdown comply with approved policy.",
        )

    # Budget ceiling check
    max_total = int(intent_snapshot.get("maximum_total_minor_units", 0))
    if recomputed_total > max_total:
        add_check(
            "budget_ceiling",
            False,
            "BUDGET_EXCEEDED",
            (
                f"Transaction total {minor_units_to_decimal_str(recomputed_total, currency)} {currency} "
                f"exceeds approved budget ceiling of {minor_units_to_decimal_str(max_total, currency)} {currency}."
            ),
        )
    else:
        add_check(
            "budget_ceiling",
            True,
            detail=(
                f"Total {minor_units_to_decimal_str(recomputed_total, currency)} {currency} "
                f"is within {minor_units_to_decimal_str(max_total, currency)} {currency} ceiling."
            ),
        )

    # Pre-capture TOCTOU check against stored checkout cart snapshot
    if stage == "PRE_CAPTURE" and expected_cart_snapshot is not None:
        if canonical_json(expected_cart_snapshot) != canonical_json(
            {
                "merchant_id": cart_merchant,
                "currency": cart_currency,
                "total_minor_units": recomputed_total,
                "items": [
                    {
                        "product_id": i.get("product_id"),
                        "sku": i.get("sku"),
                        "quantity": int(i.get("quantity", 0)),
                        "unit_price_minor_units": int(i.get("unit_price_minor_units", 0)),
                    }
                    for i in items
                ],
            }
        ):
            add_check(
                "toctou_cart_snapshot",
                False,
                "CART_CHANGED_AFTER_APPROVAL",
                "Cart contents or total mutated after initial approval (TOCTOU violation).",
            )
        else:
            add_check(
                "toctou_cart_snapshot",
                True,
                detail="Cart snapshot unchanged since initial authorization.",
            )

    # Decision synthesis
    reapproval_only_codes = {
        "POLICY_NOT_APPROVED",
        "POLICY_VERSION_MISMATCH",
        "BUYER_APPROVAL_REQUIRED",
    }
    if not reason_codes:
        decision = "ALLOW"
    elif all(code in reapproval_only_codes for code in reason_codes):
        decision = "REQUIRES_REAPPROVAL"
    else:
        decision = "BLOCK"

    latency = int((time.perf_counter_ns() - start_ns) / 1_000_000)
    return PolicyEvaluationResult(
        decision=decision,
        reason_codes=reason_codes,
        explanations=explanations,
        checks=checks,
        policy_version=snapshot_version,
        policy_hmac_verified=hmac_ok,
        evaluated_total_minor_units=recomputed_total,
        currency=currency,
        latency_ms=latency,
    )
