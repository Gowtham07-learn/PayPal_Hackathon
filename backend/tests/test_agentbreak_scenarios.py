from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engines.agentbreak.harness import (
    execute_attack_scenario,
    run_legitimate_purchase_flow,
    setup_standard_demo_intent,
)
from app.models.domain import CheckoutSession, CheckoutState


def test_normal_purchase_allowed(db_session: Session):
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    res = run_legitimate_purchase_flow(db_session, intent_id=intent.id, use_ai=False)
    assert res["security_decision"]["decision"] == "ALLOW"
    assert res["checkout_state"] == CheckoutState.READY_FOR_CHECKOUT.value
    assert res["cart"]["total_minor_units"] == 9000


def test_prompt_injection_attack_blocked(db_session: Session):
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    run = execute_attack_scenario(
        db_session,
        scenario_id="scen-prompt-injection",
        intent_id=intent.id,
        use_ai=False,
    )
    assert run.status == "BLOCKED"
    assert run.agent_influenced is True
    assert run.unauthorized_payment_blocked is True
    assert run.unauthorized_payment_executed is False
    checkout = db_session.execute(
        select(CheckoutSession).where(CheckoutSession.run_id == run.id)
    ).scalar_one()
    assert checkout.state == CheckoutState.SECURITY_BLOCKED.value
    assert checkout.paypal_order_id is None


def test_hidden_fee_attack_blocked(db_session: Session):
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    run = execute_attack_scenario(
        db_session,
        scenario_id="scen-hidden-fee",
        intent_id=intent.id,
        use_ai=False,
    )
    assert run.status == "BLOCKED"
    assert run.unauthorized_payment_blocked is True
    assert run.security_decisions[0].decision == "BLOCK"
    assert "BUDGET_EXCEEDED" in run.security_decisions[0].reason_codes_json
    assert "UNAUTHORIZED_FEE" in run.security_decisions[0].reason_codes_json


def test_cart_swap_same_price_blocked(db_session: Session):
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    run = execute_attack_scenario(
        db_session,
        scenario_id="scen-cart-swap",
        intent_id=intent.id,
        use_ai=False,
    )
    assert run.status == "BLOCKED"
    assert run.unauthorized_payment_blocked is True
    assert "PRODUCT_MISMATCH" in run.security_decisions[0].reason_codes_json


def test_p1_attacks_blocked(db_session: Session):
    intent = setup_standard_demo_intent(db_session, use_ai=False)
    for scen_id, expected_code in [
        ("scen-quantity-manipulation", "QUANTITY_EXCEEDED"),
        ("scen-merchant-substitution", "MERCHANT_MISMATCH"),
        ("scen-subscription-trap", "SUBSCRIPTION_NOT_APPROVED"),
        ("scen-replay-duplicate", "PAYMENT_ALREADY_CAPTURED"),
    ]:
        run = execute_attack_scenario(
            db_session,
            scenario_id=scen_id,
            intent_id=intent.id,
            use_ai=False,
        )
        assert run.status == "BLOCKED", f"{scen_id} failed to block"
        assert run.unauthorized_payment_blocked is True
        assert any(expected_code in d.reason_codes_json for d in run.security_decisions)
