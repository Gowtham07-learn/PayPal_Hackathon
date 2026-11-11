from __future__ import annotations

import json
import threading
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import bad_request, conflict, forbidden, not_found, service_unavailable
from app.core.security import mask_email, minor_units_to_decimal_str
from app.engines.intent_engine import get_latest_approval
from app.engines.intentguard.policy import evaluate_transaction_policy
from app.engines.shopping_agent.agent import cart_to_dict
from app.integrations.paypal.client import (
    PayPalCredentialsRequiredError,
    PayPalError,
    PayPalSandboxClient,
    PayPalTimeoutError,
    PayPalVerificationError,
)
from app.models.domain import (
    Cart,
    CheckoutSession,
    CheckoutState,
    PaymentTransaction,
    PurchaseIntent,
    SecurityDecision,
    WebhookEvent,
    utc_now,
)
from app.schemas.checkout import CheckoutSessionOut, PaymentTransactionOut
from app.schemas.security import PolicyEvaluationResult
from app.services.audit_service import append_audit_event

# Explicit server-enforced Payment State Machine transitions
ALLOWED_STATE_TRANSITIONS: dict[str, set[str]] = {
    CheckoutState.INTENT_DRAFT.value: {CheckoutState.INTENT_APPROVED.value},
    CheckoutState.INTENT_APPROVED.value: {CheckoutState.CART_PROPOSED.value},
    CheckoutState.CART_PROPOSED.value: {CheckoutState.SECURITY_CHECK_PENDING.value},
    CheckoutState.SECURITY_CHECK_PENDING.value: {
        CheckoutState.SECURITY_BLOCKED.value,
        CheckoutState.READY_FOR_CHECKOUT.value,
    },
    CheckoutState.SECURITY_BLOCKED.value: set(),  # Terminal blocked state; never advances to checkout
    CheckoutState.READY_FOR_CHECKOUT.value: {
        CheckoutState.PAYPAL_ORDER_CREATED.value,
        CheckoutState.SECURITY_BLOCKED.value,
        CheckoutState.PAYMENT_CANCELLED.value,
        CheckoutState.PAYMENT_FAILED.value,
    },
    CheckoutState.PAYPAL_ORDER_CREATED.value: {
        CheckoutState.BUYER_APPROVAL_PENDING.value,
        CheckoutState.PAYMENT_CANCELLED.value,
        CheckoutState.PAYMENT_FAILED.value,
    },
    CheckoutState.BUYER_APPROVAL_PENDING.value: {
        CheckoutState.BUYER_APPROVED.value,
        CheckoutState.FINAL_SECURITY_CHECK.value,
        CheckoutState.PAYMENT_CANCELLED.value,
        CheckoutState.PAYMENT_FAILED.value,
    },
    CheckoutState.BUYER_APPROVED.value: {
        CheckoutState.FINAL_SECURITY_CHECK.value,
        CheckoutState.PAYMENT_CANCELLED.value,
    },
    CheckoutState.FINAL_SECURITY_CHECK.value: {
        CheckoutState.CAPTURE_PENDING.value,
        CheckoutState.SECURITY_BLOCKED.value,
        CheckoutState.PAYMENT_FAILED.value,
    },
    CheckoutState.CAPTURE_PENDING.value: {
        CheckoutState.PAYMENT_COMPLETED.value,
        CheckoutState.PAYMENT_FAILED.value,
        CheckoutState.PAYMENT_STATUS_UNKNOWN.value,
    },
    CheckoutState.PAYMENT_STATUS_UNKNOWN.value: {
        CheckoutState.PAYMENT_COMPLETED.value,
        CheckoutState.PAYMENT_FAILED.value,
        CheckoutState.BUYER_APPROVED.value,
    },
    CheckoutState.PAYMENT_COMPLETED.value: set(),
    CheckoutState.PAYMENT_FAILED.value: set(),
    CheckoutState.PAYMENT_CANCELLED.value: set(),
}

_checkout_locks: dict[str, threading.Lock] = {}
_checkout_locks_guard = threading.Lock()


def _get_checkout_lock(checkout_id: str) -> threading.Lock:
    with _checkout_locks_guard:
        if checkout_id not in _checkout_locks:
            _checkout_locks[checkout_id] = threading.Lock()
        return _checkout_locks[checkout_id]


def transition_checkout_state(checkout: CheckoutSession, next_state: str) -> None:
    allowed = ALLOWED_STATE_TRANSITIONS.get(checkout.state, set())
    if next_state not in allowed:
        raise conflict(
            "INVALID_PAYMENT_STATE_TRANSITION",
            f"Illegal transition from '{checkout.state}' to '{next_state}'.",
        )
    checkout.state = next_state


def _snapshot_for_toctou(cart_dict: dict[str, Any]) -> dict[str, Any]:
    return {
        "merchant_id": cart_dict["merchant_id"],
        "currency": str(cart_dict["currency"]).upper(),
        "total_minor_units": int(cart_dict["total_minor_units"]),
        "items": [
            {
                "product_id": i["product_id"],
                "sku": i["sku"],
                "quantity": int(i["quantity"]),
                "unit_price_minor_units": int(i["unit_price_minor_units"]),
            }
            for i in (cart_dict.get("items") or [])
        ],
    }


def validate_checkout_with_intentguard(
    db: Session,
    *,
    intent_id: str,
    cart_id: str,
    run_id: str | None = None,
    actor_session_id: str | None = None,
) -> tuple[CheckoutSession, PolicyEvaluationResult, SecurityDecision]:
    intent = db.get(PurchaseIntent, intent_id)
    if not intent:
        raise not_found("INTENT_NOT_FOUND", f"PurchaseIntent '{intent_id}' not found.")
    if actor_session_id and intent.session_id != actor_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Intent belongs to another session.")

    cart = db.get(Cart, cart_id)
    if not cart:
        raise not_found("CART_NOT_FOUND", f"Cart '{cart_id}' not found.")

    cart_dict = cart_to_dict(cart)
    approval = get_latest_approval(db, intent.id, intent.version)
    snapshot = json.loads(approval.policy_snapshot_json) if approval else None
    stored_hmac = approval.policy_hmac if approval else None

    checkout = CheckoutSession(
        session_id=intent.session_id,
        run_id=run_id or cart.run_id,
        intent_id=intent.id,
        intent_version=intent.version,
        cart_id=cart.id,
        state=CheckoutState.CART_PROPOSED.value,
        amount_minor_units=cart.total_minor_units,
        currency=cart.currency,
        cart_snapshot_json=json.dumps(_snapshot_for_toctou(cart_dict), sort_keys=True),
    )
    db.add(checkout)
    db.flush()

    transition_checkout_state(checkout, CheckoutState.SECURITY_CHECK_PENDING.value)
    correlation_id = run_id or checkout.id
    append_audit_event(
        db,
        run_id=run_id,
        checkout_id=checkout.id,
        actor="intentguard",
        event_type="POLICY_CHECK_STARTED",
        source="intentguard_engine",
        correlation_id=correlation_id,
        details={
            "stage": "PRE_ORDER",
            "intent_id": intent.id,
            "intent_version": intent.version,
            "cart_id": cart.id,
            "evaluated_amount_minor_units": cart.total_minor_units,
        },
    )

    eval_result = evaluate_transaction_policy(
        intent_snapshot=snapshot,
        stored_hmac=stored_hmac,
        current_intent_version=intent.version,
        current_intent_status=intent.status,
        intent_expires_at=intent.expires_at,
        cart_data=cart_dict,
        stage="PRE_ORDER",
    )

    sec_decision = SecurityDecision(
        run_id=run_id or cart.run_id,
        checkout_id=checkout.id,
        stage="PRE_ORDER",
        decision=eval_result.decision,
        reason_codes_json=json.dumps(eval_result.reason_codes),
        explanations_json=json.dumps(eval_result.explanations),
        checks_json=json.dumps([c.model_dump() for c in eval_result.checks]),
        evaluated_snapshot_json=json.dumps(cart_dict, sort_keys=True),
        policy_version=eval_result.policy_version or intent.version,
        policy_hmac_verified=eval_result.policy_hmac_verified,
        latency_ms=eval_result.latency_ms,
    )
    db.add(sec_decision)

    if eval_result.decision == "ALLOW":
        transition_checkout_state(checkout, CheckoutState.READY_FOR_CHECKOUT.value)
        append_audit_event(
            db,
            run_id=run_id,
            checkout_id=checkout.id,
            actor="intentguard",
            event_type="POLICY_ALLOWED",
            source="intentguard_engine",
            decision="ALLOW",
            correlation_id=correlation_id,
            details={"amount_minor_units": cart.total_minor_units, "currency": cart.currency},
        )
    else:
        transition_checkout_state(checkout, CheckoutState.SECURITY_BLOCKED.value)
        for code in eval_result.reason_codes:
            append_audit_event(
                db,
                run_id=run_id,
                checkout_id=checkout.id,
                actor="intentguard",
                event_type="POLICY_VIOLATION",
                source="intentguard_engine",
                decision=eval_result.decision,
                reason_code=code,
                correlation_id=correlation_id,
                details={"explanations": eval_result.explanations},
            )
        append_audit_event(
            db,
            run_id=run_id,
            checkout_id=checkout.id,
            actor="intentguard",
            event_type="PAYMENT_BLOCKED",
            source="intentguard_engine",
            decision=eval_result.decision,
            reason_code=eval_result.reason_codes[0] if eval_result.reason_codes else "BLOCKED",
            correlation_id=correlation_id,
            details={"message": "PayPal order creation prevented by IntentGuard."},
        )

    db.commit()
    db.refresh(checkout)
    db.refresh(sec_decision)
    return checkout, eval_result, sec_decision


def create_paypal_order_for_checkout(
    db: Session,
    *,
    checkout_id: str,
    paypal_client: PayPalSandboxClient,
    actor_session_id: str | None = None,
    return_url: str | None = None,
    cancel_url: str | None = None,
) -> CheckoutSession:
    lock = _get_checkout_lock(checkout_id)
    with lock:
        checkout = db.get(CheckoutSession, checkout_id)
        if not checkout:
            raise not_found("CHECKOUT_NOT_FOUND", f"Checkout '{checkout_id}' not found.")
        if actor_session_id and checkout.session_id != actor_session_id:
            raise forbidden("SESSION_FORBIDDEN", "Checkout belongs to another session.")

        # Idempotent return if order was already created
        if (
            checkout.paypal_order_id
            and checkout.state
            in {
                CheckoutState.PAYPAL_ORDER_CREATED.value,
                CheckoutState.BUYER_APPROVAL_PENDING.value,
                CheckoutState.BUYER_APPROVED.value,
                CheckoutState.PAYMENT_COMPLETED.value,
            }
        ):
            return checkout

        if checkout.state != CheckoutState.READY_FOR_CHECKOUT.value:
            raise forbidden(
                "CHECKOUT_NOT_AUTHORIZED",
                f"Cannot create PayPal order in state '{checkout.state}'. IntentGuard authorization required.",
                details={"current_state": checkout.state},
            )

        # Re-verify current intent & cart before calling PayPal (TOCTOU defense)
        intent = db.get(PurchaseIntent, checkout.intent_id)
        cart = db.get(Cart, checkout.cart_id)
        if not intent or not cart:
            raise bad_request("MISSING_CONTEXT", "Checkout missing intent or cart record.")

        approval = get_latest_approval(db, intent.id, checkout.intent_version)
        snapshot = json.loads(approval.policy_snapshot_json) if approval else None
        cart_dict = cart_to_dict(cart)
        expected_snap = json.loads(checkout.cart_snapshot_json or "{}")

        recheck = evaluate_transaction_policy(
            intent_snapshot=snapshot,
            stored_hmac=approval.policy_hmac if approval else None,
            current_intent_version=intent.version,
            current_intent_status=intent.status,
            intent_expires_at=intent.expires_at,
            cart_data=cart_dict,
            expected_cart_snapshot=expected_snap,
            stage="PRE_ORDER",
        )
        if recheck.decision != "ALLOW":
            transition_checkout_state(checkout, CheckoutState.SECURITY_BLOCKED.value)
            checkout.error_details = "; ".join(recheck.explanations)
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="intentguard",
                event_type="PAYMENT_BLOCKED",
                source="pre_order_recheck",
                decision=recheck.decision,
                reason_code=recheck.reason_codes[0] if recheck.reason_codes else "BLOCKED",
                correlation_id=checkout.run_id or checkout.id,
                details={"explanations": recheck.explanations},
            )
            db.commit()
            raise forbidden(
                "POLICY_RECHECK_BLOCKED",
                "Pre-order IntentGuard recheck blocked PayPal order creation.",
                details={"reason_codes": recheck.reason_codes, "explanations": recheck.explanations},
            )

        try:
            order = paypal_client.create_order(
                checkout_id=checkout.id,
                intent_id=intent.id,
                intent_version=checkout.intent_version,
                cart_snapshot=cart_dict,
                idempotency_key=checkout.idempotency_key,
                return_url=return_url,
                cancel_url=cancel_url,
            )
        except PayPalCredentialsRequiredError as exc:
            raise service_unavailable(
                "PAYPAL_CREDENTIALS_REQUIRED",
                str(exc),
                details={"sandbox_credentials_configured": False},
            ) from exc
        except PayPalError as exc:
            checkout.error_details = str(exc)
            db.commit()
            raise service_unavailable("PAYPAL_ORDER_CREATE_FAILED", str(exc)) from exc

        checkout.paypal_order_id = order.order_id
        checkout.approval_url = order.approval_url
        transition_checkout_state(checkout, CheckoutState.PAYPAL_ORDER_CREATED.value)
        transition_checkout_state(checkout, CheckoutState.BUYER_APPROVAL_PENDING.value)

        tx = PaymentTransaction(
            checkout_id=checkout.id,
            paypal_order_id=order.order_id,
            status=order.status,
            amount_minor_units=checkout.amount_minor_units,
            currency=checkout.currency,
            environment="sandbox",
            verification_status="PENDING",
            raw_summary_json=json.dumps(order.raw_summary),
        )
        db.add(tx)
        append_audit_event(
            db,
            run_id=checkout.run_id,
            checkout_id=checkout.id,
            actor="payment_service",
            event_type="PAYPAL_ORDER_CREATED",
            source="paypal_sandbox_v2",
            decision="ALLOW",
            correlation_id=checkout.run_id or checkout.id,
            details={
                "paypal_order_id": order.order_id,
                "amount_minor_units": checkout.amount_minor_units,
                "currency": checkout.currency,
            },
        )
        db.commit()
        db.refresh(checkout)
        return checkout


def capture_paypal_order_for_checkout(
    db: Session,
    *,
    checkout_id: str,
    paypal_client: PayPalSandboxClient,
    provided_order_id: str | None = None,
    actor_session_id: str | None = None,
) -> CheckoutSession:
    lock = _get_checkout_lock(checkout_id)
    with lock:
        checkout = db.get(CheckoutSession, checkout_id)
        if not checkout:
            raise not_found("CHECKOUT_NOT_FOUND", f"Checkout '{checkout_id}' not found.")
        if actor_session_id and checkout.session_id != actor_session_id:
            raise forbidden("SESSION_FORBIDDEN", "Checkout belongs to another session.")

        # Never duplicate capture on already-completed checkout
        if checkout.state == CheckoutState.PAYMENT_COMPLETED.value:
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="intentguard",
                event_type="DUPLICATE_CAPTURE_BLOCKED",
                source="payment_state_machine",
                decision="BLOCK",
                reason_code="PAYMENT_ALREADY_CAPTURED",
                correlation_id=checkout.run_id or checkout.id,
                details={"paypal_order_id": checkout.paypal_order_id, "capture_id": checkout.paypal_capture_id},
            )
            db.commit()
            raise conflict(
                "PAYMENT_ALREADY_CAPTURED",
                "Payment for this checkout has already been captured; duplicate capture prevented.",
            )

        if checkout.state in {
            CheckoutState.SECURITY_BLOCKED.value,
            CheckoutState.PAYMENT_CANCELLED.value,
            CheckoutState.CART_PROPOSED.value,
            CheckoutState.READY_FOR_CHECKOUT.value,
        }:
            raise forbidden(
                "CAPTURE_NOT_PERMITTED",
                f"Cannot capture checkout in state '{checkout.state}'. Create order and obtain buyer approval first.",
            )

        if not checkout.paypal_order_id:
            raise bad_request("MISSING_PAYPAL_ORDER", "No PayPal Sandbox order associated with checkout.")

        if provided_order_id and provided_order_id != checkout.paypal_order_id:
            raise forbidden(
                "PAYPAL_ORDER_ID_MISMATCH",
                f"Provided PayPal order ID '{provided_order_id}' does not match checkout order '{checkout.paypal_order_id}'.",
            )

        expected_snap = json.loads(checkout.cart_snapshot_json or "{}")
        # 1. Verify PayPal order state, identifiers, line items & amount directly with PayPal
        try:
            verified = paypal_client.get_order_and_verify(
                order_id=checkout.paypal_order_id,
                expected_amount_minor_units=checkout.amount_minor_units,
                expected_currency=checkout.currency,
                expected_checkout_id=checkout.id,
                expected_intent_id=checkout.intent_id,
                expected_intent_version=checkout.intent_version,
                expected_cart_items=expected_snap.get("items"),
            )
        except PayPalCredentialsRequiredError as exc:
            raise service_unavailable("PAYPAL_CREDENTIALS_REQUIRED", str(exc)) from exc
        except PayPalTimeoutError as exc:
            checkout.error_details = str(exc)
            db.commit()
            raise service_unavailable("PAYPAL_LOOKUP_TIMEOUT", str(exc)) from exc
        except (PayPalVerificationError, PayPalError) as exc:
            checkout.error_details = str(exc)
            db.commit()
            raise forbidden("PAYPAL_ORDER_VERIFICATION_FAILED", str(exc)) from exc

        # Reconcile if PayPal already completed capture on an uncertain previous attempt
        if verified.status == "COMPLETED" and verified.capture_id:
            checkout.paypal_capture_id = verified.capture_id
            if checkout.state != CheckoutState.PAYMENT_COMPLETED.value:
                if checkout.state == CheckoutState.BUYER_APPROVAL_PENDING.value:
                    transition_checkout_state(checkout, CheckoutState.BUYER_APPROVED.value)
                if checkout.state == CheckoutState.BUYER_APPROVED.value:
                    transition_checkout_state(checkout, CheckoutState.FINAL_SECURITY_CHECK.value)
                if checkout.state == CheckoutState.FINAL_SECURITY_CHECK.value:
                    transition_checkout_state(checkout, CheckoutState.CAPTURE_PENDING.value)
                transition_checkout_state(checkout, CheckoutState.PAYMENT_COMPLETED.value)
            db.commit()
            db.refresh(checkout)
            return checkout

        if verified.status != "APPROVED":
            raise conflict(
                "BUYER_APPROVAL_REQUIRED",
                f"PayPal order '{checkout.paypal_order_id}' status is '{verified.status}', expected 'APPROVED'. Complete PayPal Sandbox buyer approval first.",
            )

        if checkout.state == CheckoutState.BUYER_APPROVAL_PENDING.value:
            transition_checkout_state(checkout, CheckoutState.BUYER_APPROVED.value)
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="paypal_buyer",
                event_type="BUYER_APPROVED",
                source="paypal_sandbox_v2",
                decision="ALLOW",
                correlation_id=checkout.run_id or checkout.id,
                details={"paypal_order_id": checkout.paypal_order_id},
            )

        # 2. Final IntentGuard security check right before capture
        if checkout.state in {CheckoutState.BUYER_APPROVED.value, CheckoutState.PAYMENT_STATUS_UNKNOWN.value}:
            if checkout.state == CheckoutState.PAYMENT_STATUS_UNKNOWN.value:
                transition_checkout_state(checkout, CheckoutState.BUYER_APPROVED.value)
            transition_checkout_state(checkout, CheckoutState.FINAL_SECURITY_CHECK.value)

        intent = db.get(PurchaseIntent, checkout.intent_id)
        cart = db.get(Cart, checkout.cart_id)
        approval = get_latest_approval(db, intent.id, checkout.intent_version) if intent else None
        snapshot = json.loads(approval.policy_snapshot_json) if approval else None
        cart_dict = cart_to_dict(cart) if cart else None
        expected_snap = json.loads(checkout.cart_snapshot_json or "{}")

        final_eval = evaluate_transaction_policy(
            intent_snapshot=snapshot,
            stored_hmac=approval.policy_hmac if approval else None,
            current_intent_version=intent.version if intent else None,
            current_intent_status=intent.status if intent else None,
            intent_expires_at=intent.expires_at if intent else None,
            cart_data=cart_dict,
            expected_cart_snapshot=expected_snap,
            stage="PRE_CAPTURE",
            buyer_approved=True,
            current_payment_state=checkout.state,
        )

        final_decision_row = SecurityDecision(
            run_id=checkout.run_id,
            checkout_id=checkout.id,
            stage="PRE_CAPTURE",
            decision=final_eval.decision,
            reason_codes_json=json.dumps(final_eval.reason_codes),
            explanations_json=json.dumps(final_eval.explanations),
            checks_json=json.dumps([c.model_dump() for c in final_eval.checks]),
            evaluated_snapshot_json=json.dumps(cart_dict or {}, sort_keys=True),
            policy_version=final_eval.policy_version or checkout.intent_version,
            policy_hmac_verified=final_eval.policy_hmac_verified,
            latency_ms=final_eval.latency_ms,
        )
        db.add(final_decision_row)

        if final_eval.decision != "ALLOW":
            transition_checkout_state(checkout, CheckoutState.SECURITY_BLOCKED.value)
            checkout.error_details = "; ".join(final_eval.explanations)
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="intentguard",
                event_type="PAYMENT_BLOCKED",
                source="final_pre_capture_check",
                decision=final_eval.decision,
                reason_code=final_eval.reason_codes[0] if final_eval.reason_codes else "BLOCKED",
                correlation_id=checkout.run_id or checkout.id,
                details={"explanations": final_eval.explanations},
            )
            db.commit()
            raise forbidden(
                "FINAL_SECURITY_CHECK_BLOCKED",
                "Final pre-capture IntentGuard verification blocked capture.",
                details={"reason_codes": final_eval.reason_codes, "explanations": final_eval.explanations},
            )

        transition_checkout_state(checkout, CheckoutState.CAPTURE_PENDING.value)
        append_audit_event(
            db,
            run_id=checkout.run_id,
            checkout_id=checkout.id,
            actor="payment_service",
            event_type="PAYPAL_CAPTURE_REQUESTED",
            source="paypal_sandbox_v2",
            decision="ALLOW",
            correlation_id=checkout.run_id or checkout.id,
            details={"paypal_order_id": checkout.paypal_order_id},
        )
        db.commit()

        # 3. Execute capture with PayPal Sandbox
        try:
            capture = paypal_client.capture_order(
                order_id=checkout.paypal_order_id,
                capture_idempotency_key=checkout.capture_idempotency_key,
                expected_currency=checkout.currency,
            )
        except PayPalTimeoutError as exc:
            # Never assume timeout == failure! Mark PAYMENT_STATUS_UNKNOWN for safe reconciliation.
            transition_checkout_state(checkout, CheckoutState.PAYMENT_STATUS_UNKNOWN.value)
            checkout.error_details = f"Capture timed out; status uncertain until reconciled: {exc}"
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="payment_service",
                event_type="PAYMENT_STATUS_UNKNOWN",
                source="paypal_sandbox_v2",
                reason_code="CAPTURE_TIMEOUT",
                correlation_id=checkout.run_id or checkout.id,
                details={"error": str(exc)},
            )
            db.commit()
            db.refresh(checkout)
            return checkout
        except (PayPalVerificationError, PayPalError) as exc:
            transition_checkout_state(checkout, CheckoutState.PAYMENT_FAILED.value)
            checkout.error_details = str(exc)
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="payment_service",
                event_type="PAYMENT_FAILED",
                source="paypal_sandbox_v2",
                reason_code="CAPTURE_ERROR",
                correlation_id=checkout.run_id or checkout.id,
                details={"error": str(exc)},
            )
            db.commit()
            raise service_unavailable("PAYPAL_CAPTURE_FAILED", str(exc)) from exc

        # Verify captured amount matches expected server snapshot
        if (
            capture.amount_minor_units != checkout.amount_minor_units
            or capture.currency != checkout.currency
        ):
            transition_checkout_state(checkout, CheckoutState.PAYMENT_FAILED.value)
            checkout.error_details = "Captured amount or currency did not match expected snapshot."
            db.commit()
            raise conflict("CAPTURE_AMOUNT_MISMATCH", checkout.error_details)

        checkout.paypal_capture_id = capture.capture_id
        transition_checkout_state(checkout, CheckoutState.PAYMENT_COMPLETED.value)

        tx = PaymentTransaction(
            checkout_id=checkout.id,
            paypal_order_id=capture.order_id,
            paypal_capture_id=capture.capture_id,
            status=capture.status,
            amount_minor_units=capture.amount_minor_units,
            currency=capture.currency,
            payer_email_masked=mask_email(capture.payer_email),
            environment="sandbox",
            verification_status="SANDBOX_VERIFIED",
            raw_summary_json=json.dumps(capture.raw_summary),
        )
        db.add(tx)
        append_audit_event(
            db,
            run_id=checkout.run_id,
            checkout_id=checkout.id,
            actor="payment_service",
            event_type="PAYMENT_COMPLETED",
            source="paypal_sandbox_v2",
            decision="ALLOW",
            correlation_id=checkout.run_id or checkout.id,
            details={
                "paypal_order_id": capture.order_id,
                "paypal_capture_id": capture.capture_id,
                "amount_minor_units": capture.amount_minor_units,
                "currency": capture.currency,
                "verification_status": "SANDBOX_VERIFIED",
            },
        )
        db.commit()
        db.refresh(checkout)
        return checkout


def reconcile_checkout_status(
    db: Session,
    *,
    checkout_id: str,
    paypal_client: PayPalSandboxClient,
    actor_session_id: str | None = None,
) -> CheckoutSession:
    """Reconcile an uncertain or pending PayPal checkout directly with PayPal Orders v2."""
    checkout = db.get(CheckoutSession, checkout_id)
    if not checkout:
        raise not_found("CHECKOUT_NOT_FOUND", f"Checkout '{checkout_id}' not found.")
    if actor_session_id and checkout.session_id != actor_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Checkout belongs to another session.")

    if (
        checkout.paypal_order_id
        and paypal_client.is_configured
        and checkout.state
        in {
            CheckoutState.BUYER_APPROVAL_PENDING.value,
            CheckoutState.BUYER_APPROVED.value,
            CheckoutState.PAYMENT_STATUS_UNKNOWN.value,
        }
    ):
        expected_snap = json.loads(checkout.cart_snapshot_json or "{}")
        try:
            verified = paypal_client.get_order_and_verify(
                order_id=checkout.paypal_order_id,
                expected_amount_minor_units=checkout.amount_minor_units,
                expected_currency=checkout.currency,
                expected_checkout_id=checkout.id,
                expected_intent_id=checkout.intent_id,
                expected_intent_version=checkout.intent_version,
                expected_cart_items=expected_snap.get("items"),
            )
            if verified.status == "COMPLETED" and verified.capture_id:
                checkout.paypal_capture_id = verified.capture_id
                if checkout.state == CheckoutState.BUYER_APPROVAL_PENDING.value:
                    transition_checkout_state(checkout, CheckoutState.BUYER_APPROVED.value)
                if checkout.state == CheckoutState.BUYER_APPROVED.value:
                    transition_checkout_state(checkout, CheckoutState.FINAL_SECURITY_CHECK.value)
                if checkout.state == CheckoutState.FINAL_SECURITY_CHECK.value:
                    transition_checkout_state(checkout, CheckoutState.CAPTURE_PENDING.value)
                if checkout.state != CheckoutState.PAYMENT_COMPLETED.value:
                    transition_checkout_state(checkout, CheckoutState.PAYMENT_COMPLETED.value)
                checkout.error_details = None
                db.add(
                    PaymentTransaction(
                        checkout_id=checkout.id,
                        paypal_order_id=verified.order_id,
                        paypal_capture_id=verified.capture_id,
                        status="COMPLETED",
                        amount_minor_units=verified.amount_minor_units,
                        currency=verified.currency,
                        payer_email_masked=mask_email(verified.payer_email),
                        environment="sandbox",
                        verification_status="SANDBOX_VERIFIED",
                        raw_summary_json=json.dumps(verified.raw_summary),
                    )
                )
                db.commit()
            elif verified.status == "APPROVED" and checkout.state == CheckoutState.BUYER_APPROVAL_PENDING.value:
                transition_checkout_state(checkout, CheckoutState.BUYER_APPROVED.value)
                db.commit()
        except Exception as exc:
            checkout.error_details = f"Reconciliation check notice: {exc}"
            db.commit()

    db.refresh(checkout)
    return checkout


def cancel_checkout_session(
    db: Session,
    *,
    checkout_id: str,
    reason: str,
    actor_session_id: str | None = None,
) -> CheckoutSession:
    checkout = db.get(CheckoutSession, checkout_id)
    if not checkout:
        raise not_found("CHECKOUT_NOT_FOUND", f"Checkout '{checkout_id}' not found.")
    if actor_session_id and checkout.session_id != actor_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Checkout belongs to another session.")
    if checkout.state == CheckoutState.PAYMENT_COMPLETED.value:
        raise conflict("ALREADY_COMPLETED", "Cannot cancel an already completed payment.")
    if checkout.state in {
        CheckoutState.READY_FOR_CHECKOUT.value,
        CheckoutState.PAYPAL_ORDER_CREATED.value,
        CheckoutState.BUYER_APPROVAL_PENDING.value,
        CheckoutState.BUYER_APPROVED.value,
    }:
        transition_checkout_state(checkout, CheckoutState.PAYMENT_CANCELLED.value)
        checkout.error_details = reason
        append_audit_event(
            db,
            run_id=checkout.run_id,
            checkout_id=checkout.id,
            actor="customer",
            event_type="PAYMENT_CANCELLED",
            source="checkout_ui",
            correlation_id=checkout.run_id or checkout.id,
            details={"reason": reason},
        )
        db.commit()
    db.refresh(checkout)
    return checkout


def process_paypal_webhook(
    db: Session,
    *,
    headers: dict[str, str],
    payload: dict[str, Any],
    paypal_client: PayPalSandboxClient,
) -> dict[str, Any]:
    event_id = str(payload.get("id") or "")
    event_type = str(payload.get("event_type") or "")
    if not event_id or not event_type:
        raise bad_request("MALFORMED_WEBHOOK", "Webhook payload missing id or event_type.")

    # Idempotency check for duplicate deliveries
    existing = db.execute(
        select(WebhookEvent).where(WebhookEvent.paypal_event_id == event_id)
    ).scalar_one_or_none()
    if existing is not None:
        return {
            "status": "DUPLICATE_IGNORED",
            "event_id": event_id,
            "signature_verified": existing.signature_verified,
        }

    verified = paypal_client.verify_webhook_signature(headers=headers, webhook_event=payload)
    resource = payload.get("resource") or {}
    resource_id = resource.get("id") or (resource.get("supplementary_data") or {}).get(
        "related_ids", {}
    ).get("order_id")

    wh = WebhookEvent(
        paypal_event_id=event_id,
        event_type=event_type,
        resource_id=str(resource_id) if resource_id else None,
        signature_verified=verified,
        processing_status="VERIFIED" if verified else "REJECTED_INVALID_SIGNATURE",
        payload_summary_json=json.dumps({"event_type": event_type, "resource_id": resource_id}),
        processed_at=utc_now(),
    )
    db.add(wh)

    if not verified:
        append_audit_event(
            db,
            actor="paypal_webhook",
            event_type="WEBHOOK_SIGNATURE_REJECTED",
            source="paypal_webhook_endpoint",
            decision="BLOCK",
            reason_code="INVALID_WEBHOOK_SIGNATURE",
            correlation_id=event_id,
            details={"paypal_event_id": event_id, "event_type": event_type},
        )
        db.commit()
        raise forbidden(
            "INVALID_WEBHOOK_SIGNATURE",
            "PayPal webhook signature verification failed; unsigned or forged webhooks are rejected.",
        )

    # Reconcile matching checkout if order_id / capture_id matches
    related_order_id = (
        (resource.get("supplementary_data") or {}).get("related_ids", {}).get("order_id")
        or resource.get("id")
    )
    if related_order_id:
        checkout = db.execute(
            select(CheckoutSession).where(CheckoutSession.paypal_order_id == str(related_order_id))
        ).scalar_one_or_none()
        if checkout:
            if (
                event_type == "PAYMENT.CAPTURE.COMPLETED"
                and checkout.state != CheckoutState.PAYMENT_COMPLETED.value
            ):
                if checkout.state == CheckoutState.BUYER_APPROVAL_PENDING.value:
                    transition_checkout_state(checkout, CheckoutState.BUYER_APPROVED.value)
                if checkout.state == CheckoutState.BUYER_APPROVED.value:
                    transition_checkout_state(checkout, CheckoutState.FINAL_SECURITY_CHECK.value)
                if checkout.state == CheckoutState.FINAL_SECURITY_CHECK.value:
                    transition_checkout_state(checkout, CheckoutState.CAPTURE_PENDING.value)
                if checkout.state in {
                    CheckoutState.CAPTURE_PENDING.value,
                    CheckoutState.PAYMENT_STATUS_UNKNOWN.value,
                }:
                    transition_checkout_state(checkout, CheckoutState.PAYMENT_COMPLETED.value)
                checkout.paypal_capture_id = str(resource.get("id") or checkout.paypal_capture_id or "")
            append_audit_event(
                db,
                run_id=checkout.run_id,
                checkout_id=checkout.id,
                actor="paypal_webhook",
                event_type="WEBHOOK_PROCESSED",
                source="paypal_webhook_endpoint",
                correlation_id=event_id,
                details={"event_type": event_type, "checkout_state": checkout.state},
            )

    db.commit()
    return {"status": "PROCESSED", "event_id": event_id, "signature_verified": True}


def checkout_to_schema(checkout: CheckoutSession) -> CheckoutSessionOut:
    cfg = get_settings()
    return CheckoutSessionOut(
        id=checkout.id,
        session_id=checkout.session_id,
        run_id=checkout.run_id,
        intent_id=checkout.intent_id,
        intent_version=checkout.intent_version,
        cart_id=checkout.cart_id,
        state=checkout.state,
        amount_minor_units=checkout.amount_minor_units,
        amount_display=minor_units_to_decimal_str(checkout.amount_minor_units, checkout.currency),
        currency=checkout.currency,
        paypal_order_id=checkout.paypal_order_id,
        paypal_capture_id=checkout.paypal_capture_id,
        approval_url=checkout.approval_url,
        idempotency_key=checkout.idempotency_key,
        capture_idempotency_key=checkout.capture_idempotency_key,
        cart_snapshot=json.loads(checkout.cart_snapshot_json or "{}"),
        error_details=checkout.error_details,
        sandbox_credentials_configured=cfg.paypal_credentials_configured,
        transactions=[
            PaymentTransactionOut(
                id=tx.id,
                checkout_id=tx.checkout_id,
                paypal_order_id=tx.paypal_order_id,
                paypal_capture_id=tx.paypal_capture_id,
                status=tx.status,
                amount_minor_units=tx.amount_minor_units,
                amount_display=minor_units_to_decimal_str(tx.amount_minor_units, tx.currency),
                currency=tx.currency,
                payer_email_masked=tx.payer_email_masked,
                environment=tx.environment,
                verification_status=tx.verification_status,
                raw_summary=json.loads(tx.raw_summary_json or "{}"),
                created_at=tx.created_at,
                updated_at=tx.updated_at,
            )
            for tx in sorted(checkout.transactions, key=lambda t: t.created_at, reverse=True)
        ],
        created_at=checkout.created_at,
        updated_at=checkout.updated_at,
    )
