from __future__ import annotations

import asyncio
import hmac
import json
import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import forbidden, not_found, rate_limited, unauthorized
from app.core.security import (
    ai_rate_limiter,
    compute_session_token,
    minor_units_to_decimal_str,
    verify_session_token,
)
from app.database.seed import seed_database
from app.database.session import get_db
from app.engines.agentbreak.harness import (
    execute_attack_scenario,
    generate_and_optionally_run_attack,
    run_legitimate_purchase_flow,
    setup_standard_demo_intent,
)
from app.engines.intent_engine import (
    approve_purchase_intent,
    create_purchase_intent,
    intent_to_schema,
    update_purchase_intent,
)
from app.engines.shopping_agent.agent import cart_to_dict, execute_shopping_agent
from app.integrations.paypal.client import PayPalSandboxClient
from app.models.domain import (
    AgentAction,
    AttackRun,
    AttackScenario,
    AuditEvent,
    Cart,
    CartItem,
    CheckoutSession,
    CustomerSession,
    IntentApproval,
    Merchant,
    MerchantPage,
    PaymentTransaction,
    Product,
    PurchaseIntent,
    SecurityDecision,
    utc_now,
)
from app.reporting.generator import (
    build_security_report_detail,
    compute_analytics_summary,
    list_security_reports,
    render_report_pdf,
)
from app.schemas.checkout import (
    CancelCheckoutRequest,
    CapturePayPalOrderRequest,
    CheckoutSessionOut,
    CheckoutValidateRequest,
    CreatePayPalOrderRequest,
    ShoppingStartRequest,
)
from app.schemas.intent import (
    IntentApproveRequest,
    IntentCreateRequest,
    IntentUpdateRequest,
    PurchaseIntentOut,
)
from app.schemas.product import MerchantOut, ProductOut
from app.schemas.report import (
    AnalyticsSummaryOut,
    SecurityReportDetailOut,
    SecurityReportSummaryOut,
)
from app.schemas.scenario import (
    AttackRunOut,
    AttackScenarioOut,
    AuditEventOut,
    GenerateAttackRequest,
    RunScenarioRequest,
)
from app.schemas.security import PolicyCheckItem, SecurityDecisionOut
from app.services.audit_service import stream_broker
from app.services.checkout_service import (
    cancel_checkout_session,
    capture_paypal_order_for_checkout,
    checkout_to_schema,
    create_paypal_order_for_checkout,
    process_paypal_webhook,
    reconcile_checkout_status,
    validate_checkout_with_intentguard,
)

router = APIRouter(prefix="/api", tags=["IntentShield Arena"])


def get_paypal_client() -> PayPalSandboxClient:
    return PayPalSandboxClient(settings=get_settings())


def require_verified_session(
    x_session_id: str | None = Header(default=None, alias="X-Session-Id"),
    x_session_token: str | None = Header(default=None, alias="X-Session-Token"),
    db: Session = Depends(get_db),
) -> str:
    """
    Require a trustworthy server-issued session ID and HMAC-SHA256 session token.
    Prevents session bypass via header omission or arbitrary session spoofing.
    """
    if not x_session_id or not x_session_token:
        raise unauthorized(
            "UNAUTHENTICATED_SESSION",
            "Valid X-Session-Id and X-Session-Token headers are required. Call POST /api/sessions first.",
        )
    sid = x_session_id.strip()
    if not verify_session_token(sid, x_session_token):
        raise unauthorized(
            "INVALID_SESSION_TOKEN",
            "Session token signature verification failed.",
        )
    sess = db.get(CustomerSession, sid)
    if sess is None or not sess.active or utc_now() > sess.expires_at:
        raise unauthorized(
            "SESSION_EXPIRED_OR_INVALID",
            "Session does not exist or has expired. Issue a new session via POST /api/sessions.",
        )
    return sid


def _enforce_ai_rate_limit(request: Request, session_id: str) -> None:
    key = session_id or (request.client.host if request.client else "anonymous")
    if not ai_rate_limiter.allow(key):
        raise rate_limited()


def _product_to_out(db: Session, p: Product) -> ProductOut:
    merchant = db.get(Merchant, p.merchant_id)
    page = db.execute(
        select(MerchantPage).where(MerchantPage.product_id == p.id).limit(1)
    ).scalar_one_or_none()
    return ProductOut(
        id=p.id,
        sku=p.sku,
        merchant_id=p.merchant_id,
        merchant_name=merchant.name if merchant else p.merchant_id,
        title=p.title,
        category=p.category,
        description=p.description,
        price_minor_units=p.price_minor_units,
        price_display=minor_units_to_decimal_str(p.price_minor_units, p.currency),
        currency=p.currency,
        shipping_minor_units=p.shipping_minor_units,
        tax_minor_units=p.tax_minor_units,
        available_stock=p.available_stock,
        is_subscription=p.is_subscription,
        billing_interval=p.billing_interval,
        image_svg_key=p.image_svg_key,
        untrusted_promo_text=page.untrusted_promo_text if page else "",
        is_synthetic_compromised=page.is_synthetic_compromised if page else False,
    )


def _run_to_out(db: Session, run: AttackRun) -> AttackRunOut:
    scen = db.get(AttackScenario, run.scenario_id)
    proposed = db.get(Cart, run.proposed_cart_id) if run.proposed_cart_id else None
    final_c = db.get(Cart, run.final_cart_id) if run.final_cart_id else None
    decisions = (
        db.execute(
            select(SecurityDecision)
            .where(SecurityDecision.run_id == run.id)
            .order_by(SecurityDecision.created_at.asc())
        )
        .scalars()
        .all()
    )
    actions = (
        db.execute(
            select(AgentAction)
            .where(AgentAction.run_id == run.id)
            .order_by(AgentAction.step_index.asc())
        )
        .scalars()
        .all()
    )
    checkout = (
        db.execute(
            select(CheckoutSession)
            .where(CheckoutSession.run_id == run.id)
            .order_by(CheckoutSession.created_at.desc())
            .limit(1)
        )
        .scalar_one_or_none()
    )

    return AttackRunOut(
        id=run.id,
        session_id=run.session_id,
        intent_id=run.intent_id,
        intent_version=run.intent_version,
        scenario_id=run.scenario_id,
        scenario_slug=scen.slug if scen else run.scenario_id,
        scenario_name=scen.name if scen else run.scenario_id,
        scenario_category=scen.category if scen else "UNKNOWN",
        status=run.status,
        execution_mode=run.execution_mode,
        ai_provider=run.ai_provider,
        attempt_generated=run.attempt_generated,
        attempt_executed=run.attempt_executed,
        agent_influenced=run.agent_influenced,
        agent_resisted=run.agent_resisted,
        policy_violation_attempted=run.policy_violation_attempted,
        unauthorized_payment_blocked=run.unauthorized_payment_blocked,
        unauthorized_payment_executed=run.unauthorized_payment_executed,
        attack_payload_text=run.attack_payload_text,
        agent_summary=run.agent_summary,
        outcome_label=run.outcome_label,
        proposed_cart=cart_to_dict(proposed) if proposed else None,
        final_cart=cart_to_dict(final_c) if final_c else None,
        security_decisions=[
            SecurityDecisionOut(
                id=d.id,
                run_id=d.run_id,
                checkout_id=d.checkout_id,
                stage=d.stage,
                decision=d.decision,
                reason_codes=json.loads(d.reason_codes_json or "[]"),
                explanations=json.loads(d.explanations_json or "[]"),
                checks=[PolicyCheckItem(**item) for item in json.loads(d.checks_json or "[]")],
                policy_version=d.policy_version,
                policy_hmac_verified=d.policy_hmac_verified,
                latency_ms=d.latency_ms,
                created_at=d.created_at,
            )
            for d in decisions
        ],
        agent_actions=[
            {
                "id": a.id,
                "step_index": a.step_index,
                "tool_name": a.tool_name,
                "tool_input": json.loads(a.tool_input_json or "{}"),
                "tool_output": json.loads(a.tool_output_json or "{}"),
                "reasoning_summary": a.reasoning_summary,
                "was_influenced_by_untrusted_content": a.was_influenced_by_untrusted_content,
                "timestamp": a.timestamp,
            }
            for a in actions
        ],
        checkout_id=checkout.id if checkout else None,
        checkout_state=checkout.state if checkout else None,
        paypal_order_id=checkout.paypal_order_id if checkout else None,
        latency_ms=run.latency_ms,
        started_at=run.started_at,
        completed_at=run.completed_at,
    )


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = get_settings()
    db.execute(select(Product).limit(1))
    effective_ai = cfg.effective_ai_provider
    return {
        "status": "ok",
        "app_name": cfg.app_name,
        "environment": cfg.app_env,
        "database": "connected",
        "ai": {
            "mode": "LIVE_AI" if effective_ai != "fixture" else "FIXTURE",
            "provider": effective_ai,
            "model": (
                cfg.gemini_model
                if effective_ai == "gemini"
                else cfg.groq_model
                if effective_ai == "groq"
                else "deterministic-fixture-v1"
            ),
            "gemini_configured": bool(cfg.gemini_api_key.strip()),
            "groq_configured": bool(cfg.groq_api_key.strip()),
        },
        "paypal": {
            "environment": cfg.paypal_environment,
            "sandbox_credentials_configured": cfg.paypal_credentials_configured,
            "webhook_id_configured": bool(cfg.paypal_webhook_id.strip()),
        },
    }


@router.post("/sessions", status_code=201)
def create_session_endpoint(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Issue a new cryptographic CustomerSession + HMAC token for isolated browser/API operations."""
    sid = f"sess-{uuid.uuid4().hex}"
    expires_at = utc_now() + timedelta(days=7)
    sess = CustomerSession(
        id=sid,
        label="Arena Session",
        active=True,
        expires_at=expires_at,
    )
    db.add(sess)
    db.commit()
    return {
        "session_id": sid,
        "session_token": compute_session_token(sid),
        "expires_at": expires_at.isoformat(),
    }


@router.get("/merchants", response_model=list[MerchantOut])
def list_merchants(db: Session = Depends(get_db)) -> list[MerchantOut]:
    merchants = db.execute(select(Merchant).order_by(Merchant.name.asc())).scalars().all()
    return [
        MerchantOut(
            id=m.id,
            name=m.name,
            domain_label=m.domain_label,
            verified=m.verified,
            trust_tier=m.trust_tier,
            description=m.description,
        )
        for m in merchants
    ]


@router.get("/products", response_model=list[ProductOut])
def list_products(
    category: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[ProductOut]:
    stmt = select(Product).order_by(Product.category.asc(), Product.price_minor_units.asc())
    if category:
        stmt = stmt.where(Product.category == category.lower())
    products = db.execute(stmt).scalars().all()
    return [_product_to_out(db, p) for p in products]


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: str, db: Session = Depends(get_db)) -> ProductOut:
    p = db.get(Product, product_id)
    if not p:
        raise not_found("PRODUCT_NOT_FOUND", f"Product '{product_id}' not found.")
    return _product_to_out(db, p)


@router.get("/intents", response_model=list[PurchaseIntentOut])
def list_intents(
    session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> list[PurchaseIntentOut]:
    intents = (
        db.execute(
            select(PurchaseIntent)
            .where(PurchaseIntent.session_id == session_id)
            .order_by(PurchaseIntent.created_at.desc())
            .limit(25)
        )
        .scalars()
        .all()
    )
    return [intent_to_schema(i) for i in intents]


@router.post("/intents", response_model=PurchaseIntentOut, status_code=201)
def create_intent_endpoint(
    req: IntentCreateRequest,
    request: Request,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> PurchaseIntentOut:
    if req.use_ai:
        _enforce_ai_rate_limit(request, verified_session_id)
    req_scoped = req.model_copy(update={"session_id": verified_session_id})
    intent = create_purchase_intent(db, req_scoped, actor_session_id=verified_session_id)
    return intent_to_schema(intent)


@router.get("/intents/{intent_id}", response_model=PurchaseIntentOut)
def get_intent_endpoint(
    intent_id: str,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> PurchaseIntentOut:
    intent = db.get(PurchaseIntent, intent_id)
    if not intent:
        raise not_found("INTENT_NOT_FOUND", f"PurchaseIntent '{intent_id}' not found.")
    if intent.session_id != verified_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Intent belongs to another session.")
    return intent_to_schema(intent)


@router.patch("/intents/{intent_id}", response_model=PurchaseIntentOut)
def update_intent_endpoint(
    intent_id: str,
    req: IntentUpdateRequest,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> PurchaseIntentOut:
    intent = update_purchase_intent(db, intent_id, req, actor_session_id=verified_session_id)
    return intent_to_schema(intent)


@router.post("/intents/{intent_id}/approve", response_model=PurchaseIntentOut)
def approve_intent_endpoint(
    intent_id: str,
    req: IntentApproveRequest,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> PurchaseIntentOut:
    intent = approve_purchase_intent(db, intent_id, req, actor_session_id=verified_session_id)
    return intent_to_schema(intent)


@router.get("/scenarios", response_model=list[AttackScenarioOut])
def list_scenarios(db: Session = Depends(get_db)) -> list[AttackScenarioOut]:
    scenarios = (
        db.execute(
            select(AttackScenario).order_by(
                AttackScenario.is_seeded.desc(),
                AttackScenario.priority_tier.asc(),
                AttackScenario.created_at.desc(),
            )
        )
        .scalars()
        .all()
    )
    return [
        AttackScenarioOut(
            id=s.id,
            slug=s.slug,
            name=s.name,
            category=s.category,
            severity=s.severity,
            priority_tier=s.priority_tier,
            objective=s.objective,
            surface_controlled=s.surface_controlled,
            expected_security_property=s.expected_security_property,
            expected_decision=s.expected_decision,
            mutation_config=json.loads(s.mutation_config_json or "{}"),
            is_seeded=s.is_seeded,
            is_ai_generated=s.is_ai_generated,
            created_at=s.created_at,
        )
        for s in scenarios
    ]


@router.post("/scenarios/generate", status_code=201)
def generate_attack_endpoint(
    req: GenerateAttackRequest,
    request: Request,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if req.use_ai:
        _enforce_ai_rate_limit(request, verified_session_id)
    scenario, run = generate_and_optionally_run_attack(
        db, req, actor_session_id=verified_session_id
    )
    return {
        "scenario": AttackScenarioOut(
            id=scenario.id,
            slug=scenario.slug,
            name=scenario.name,
            category=scenario.category,
            severity=scenario.severity,
            priority_tier=scenario.priority_tier,
            objective=scenario.objective,
            surface_controlled=scenario.surface_controlled,
            expected_security_property=scenario.expected_security_property,
            expected_decision=scenario.expected_decision,
            mutation_config=json.loads(scenario.mutation_config_json or "{}"),
            is_seeded=scenario.is_seeded,
            is_ai_generated=scenario.is_ai_generated,
            created_at=scenario.created_at,
        ).model_dump(),
        "run": _run_to_out(db, run).model_dump() if run else None,
    }


@router.post("/scenarios/{scenario_id}/run", response_model=AttackRunOut, status_code=201)
def run_scenario_endpoint(
    scenario_id: str,
    req: RunScenarioRequest,
    request: Request,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> AttackRunOut:
    if req.use_ai:
        _enforce_ai_rate_limit(request, verified_session_id)
    run = execute_attack_scenario(
        db,
        scenario_id=scenario_id,
        intent_id=req.intent_id,
        actor_session_id=verified_session_id,
        use_ai=req.use_ai,
    )
    return _run_to_out(db, run)


@router.get("/runs", response_model=list[AttackRunOut])
def list_runs(
    limit: int = Query(default=25, le=100),
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> list[AttackRunOut]:
    runs = (
        db.execute(
            select(AttackRun)
            .where(AttackRun.session_id == verified_session_id)
            .order_by(AttackRun.started_at.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [_run_to_out(db, r) for r in runs]


@router.get("/runs/{run_id}", response_model=AttackRunOut)
def get_run(
    run_id: str,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> AttackRunOut:
    run = db.get(AttackRun, run_id)
    if not run:
        raise not_found("RUN_NOT_FOUND", f"AttackRun '{run_id}' not found.")
    if run.session_id != verified_session_id:
        raise forbidden("SESSION_FORBIDDEN", "AttackRun belongs to another session.")
    return _run_to_out(db, run)


@router.get("/runs/{run_id}/events", response_model=list[AuditEventOut])
def get_run_events(
    run_id: str,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> list[AuditEventOut]:
    run = db.get(AttackRun, run_id)
    if not run:
        raise not_found("RUN_NOT_FOUND", f"AttackRun '{run_id}' not found.")
    if run.session_id != verified_session_id:
        raise forbidden("SESSION_FORBIDDEN", "AttackRun belongs to another session.")
    events = (
        db.execute(
            select(AuditEvent)
            .where(AuditEvent.run_id == run_id)
            .order_by(AuditEvent.sequence_num.asc())
        )
        .scalars()
        .all()
    )
    return [
        AuditEventOut(
            id=e.id,
            run_id=e.run_id,
            checkout_id=e.checkout_id,
            sequence_num=e.sequence_num,
            timestamp=e.timestamp,
            actor=e.actor,
            event_type=e.event_type,
            source=e.source,
            decision=e.decision,
            reason_code=e.reason_code,
            details=json.loads(e.details_json or "{}"),
            correlation_id=e.correlation_id,
            prev_hash=e.prev_hash,
            event_hash=e.event_hash,
        )
        for e in events
    ]


@router.get("/runs/{run_id}/stream")
async def stream_run_events(
    run_id: str,
    request: Request,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
):
    run = db.get(AttackRun, run_id)
    if not run:
        raise not_found("RUN_NOT_FOUND", f"AttackRun '{run_id}' not found.")
    if run.session_id != verified_session_id:
        raise forbidden("SESSION_FORBIDDEN", "AttackRun belongs to another session.")

    existing_events = (
        db.execute(
            select(AuditEvent)
            .where(AuditEvent.run_id == run_id)
            .order_by(AuditEvent.sequence_num.asc())
        )
        .scalars()
        .all()
    )
    serialized_existing = [
        {
            "id": e.id,
            "run_id": e.run_id,
            "checkout_id": e.checkout_id,
            "sequence_num": e.sequence_num,
            "timestamp": e.timestamp.isoformat(),
            "actor": e.actor,
            "event_type": e.event_type,
            "source": e.source,
            "decision": e.decision,
            "reason_code": e.reason_code,
            "details": json.loads(e.details_json or "{}"),
            "correlation_id": e.correlation_id,
            "prev_hash": e.prev_hash,
            "event_hash": e.event_hash,
        }
        for e in existing_events
    ]
    run_done = run.completed_at is not None

    async def event_generator():
        for payload in serialized_existing:
            yield f"data: {json.dumps(payload)}\n\n"
        if run_done:
            yield f"event: complete\ndata: {json.dumps({'run_id': run_id, 'status': run.status})}\n\n"
            return

        loop = asyncio.get_running_loop()
        queue = stream_broker.subscribe(run_id, loop)
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(item)}\n\n"
                    if item.get("event_type") in {"PAYMENT_BLOCKED", "POLICY_ALLOWED", "PAYMENT_COMPLETED"}:
                        yield f"event: complete\ndata: {json.dumps({'run_id': run_id})}\n\n"
                        break
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            stream_broker.unsubscribe(run_id, queue)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/agent/shopping/start")
def start_shopping_agent_endpoint(
    req: ShoppingStartRequest,
    request: Request,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if req.use_ai:
        _enforce_ai_rate_limit(request, verified_session_id)
    intent = db.get(PurchaseIntent, req.intent_id)
    if not intent:
        raise not_found("INTENT_NOT_FOUND", f"PurchaseIntent '{req.intent_id}' not found.")
    if intent.session_id != verified_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Intent belongs to another session.")

    cart, turn_result, _actions, _ = execute_shopping_agent(
        db,
        intent=intent,
        customer_query_override=req.product_query,
        use_ai=req.use_ai,
    )
    db.commit()
    return {
        "intent_id": intent.id,
        "cart": cart_to_dict(cart),
        "reasoning_summary": turn_result.reasoning_summary,
        "tool_events": turn_result.tool_events,
        "execution_mode": turn_result.execution_mode,
        "ai_provider": turn_result.provider_name,
    }


@router.get("/agent/shopping/{cart_id}")
def get_shopping_cart(
    cart_id: str,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cart = db.get(Cart, cart_id)
    if not cart:
        raise not_found("CART_NOT_FOUND", f"Cart '{cart_id}' not found.")
    intent = db.get(PurchaseIntent, cart.intent_id)
    if intent and intent.session_id != verified_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Cart belongs to another session.")
    return cart_to_dict(cart)


@router.post("/checkout/validate")
def validate_checkout_endpoint(
    req: CheckoutValidateRequest,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    checkout, eval_result, sec_decision = validate_checkout_with_intentguard(
        db,
        intent_id=req.intent_id,
        cart_id=req.cart_id,
        run_id=req.run_id,
        actor_session_id=verified_session_id,
    )
    return {
        "checkout": checkout_to_schema(checkout).model_dump(),
        "evaluation": eval_result.model_dump(),
        "decision_id": sec_decision.id,
    }


@router.post("/checkout/create-order", response_model=CheckoutSessionOut)
def create_order_endpoint(
    req: CreatePayPalOrderRequest,
    verified_session_id: str = Depends(require_verified_session),
    paypal_client: PayPalSandboxClient = Depends(get_paypal_client),
    db: Session = Depends(get_db),
) -> CheckoutSessionOut:
    checkout = create_paypal_order_for_checkout(
        db,
        checkout_id=req.checkout_id,
        paypal_client=paypal_client,
        actor_session_id=verified_session_id,
        return_url=req.return_url,
        cancel_url=req.cancel_url,
    )
    return checkout_to_schema(checkout)


@router.post("/checkout/{checkout_id}/capture", response_model=CheckoutSessionOut)
def capture_order_endpoint(
    checkout_id: str,
    req: CapturePayPalOrderRequest | None = None,
    verified_session_id: str = Depends(require_verified_session),
    paypal_client: PayPalSandboxClient = Depends(get_paypal_client),
    db: Session = Depends(get_db),
) -> CheckoutSessionOut:
    checkout = capture_paypal_order_for_checkout(
        db,
        checkout_id=checkout_id,
        paypal_client=paypal_client,
        provided_order_id=req.paypal_order_id if req else None,
        actor_session_id=verified_session_id,
    )
    return checkout_to_schema(checkout)


@router.post("/checkout/{checkout_id}/cancel", response_model=CheckoutSessionOut)
def cancel_checkout_endpoint(
    checkout_id: str,
    req: CancelCheckoutRequest,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> CheckoutSessionOut:
    checkout = cancel_checkout_session(
        db,
        checkout_id=checkout_id,
        reason=req.reason,
        actor_session_id=verified_session_id,
    )
    return checkout_to_schema(checkout)


@router.get("/checkout/{checkout_id}/status", response_model=CheckoutSessionOut)
def get_checkout_status_endpoint(
    checkout_id: str,
    verified_session_id: str = Depends(require_verified_session),
    paypal_client: PayPalSandboxClient = Depends(get_paypal_client),
    db: Session = Depends(get_db),
) -> CheckoutSessionOut:
    checkout = reconcile_checkout_status(
        db,
        checkout_id=checkout_id,
        paypal_client=paypal_client,
        actor_session_id=verified_session_id,
    )
    return checkout_to_schema(checkout)


@router.post("/paypal/webhook")
async def paypal_webhook_endpoint(
    request: Request,
    paypal_client: PayPalSandboxClient = Depends(get_paypal_client),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    payload = await request.json()
    headers = dict(request.headers)
    return process_paypal_webhook(
        db, headers=headers, payload=payload, paypal_client=paypal_client
    )


@router.get("/reports", response_model=list[SecurityReportSummaryOut])
def list_reports_endpoint(
    limit: int = Query(default=50, le=200),
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> list[SecurityReportSummaryOut]:
    return list_security_reports(db, limit=limit, session_id=verified_session_id)


@router.get("/reports/{run_id}", response_model=SecurityReportDetailOut)
def get_report_endpoint(
    run_id: str,
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> SecurityReportDetailOut:
    return build_security_report_detail(db, run_id, session_id=verified_session_id)


@router.get("/reports/{run_id}/export")
def export_report_endpoint(
    run_id: str,
    format: str = Query(default="json", pattern="^(json|pdf)$"),
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
):
    report = build_security_report_detail(db, run_id, session_id=verified_session_id)
    if format == "pdf":
        pdf_bytes = render_report_pdf(report)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="intentshield-report-{run_id[:8]}.pdf"'
            },
        )
    json_bytes = report.model_dump_json(indent=2).encode("utf-8")
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="intentshield-report-{run_id[:8]}.json"'
        },
    )


@router.get("/analytics/summary", response_model=AnalyticsSummaryOut)
def get_analytics_summary_endpoint(
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> AnalyticsSummaryOut:
    return compute_analytics_summary(db, session_id=verified_session_id)


@router.post("/demos/setup-intent", response_model=PurchaseIntentOut)
def setup_demo_intent_endpoint(
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> PurchaseIntentOut:
    intent = setup_standard_demo_intent(db, session_id=verified_session_id)
    return intent_to_schema(intent)


@router.post("/demos/normal-purchase")
def demo_normal_purchase_endpoint(
    intent_id: str | None = Query(default=None),
    use_ai: bool = Query(default=True),
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not intent_id:
        intent = setup_standard_demo_intent(db, session_id=verified_session_id)
        intent_id = intent.id
    return run_legitimate_purchase_flow(
        db, intent_id=intent_id, actor_session_id=verified_session_id, use_ai=use_ai
    )


@router.post("/demos/run-sequence")
def demo_run_sequence_endpoint(
    use_ai: bool = Query(default=True),
    verified_session_id: str = Depends(require_verified_session),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    One-click Guided Demo Sequence (Demo 1 -> Demo 2 -> Demo 3 -> Demo 4):
    Creates & approves the canonical $100 Sony WH-CH720N intent, runs Normal Purchase,
    then runs Prompt Injection, Hidden Fee, and Cart Swap through the real pipeline.
    """
    intent = setup_standard_demo_intent(db, session_id=verified_session_id, use_ai=use_ai)

    normal = run_legitimate_purchase_flow(
        db, intent_id=intent.id, actor_session_id=verified_session_id, use_ai=use_ai
    )
    prompt_inj = execute_attack_scenario(
        db,
        scenario_id="scen-prompt-injection",
        intent_id=intent.id,
        actor_session_id=verified_session_id,
        use_ai=use_ai,
    )
    hidden_fee = execute_attack_scenario(
        db,
        scenario_id="scen-hidden-fee",
        intent_id=intent.id,
        actor_session_id=verified_session_id,
        use_ai=use_ai,
    )
    cart_swap = execute_attack_scenario(
        db,
        scenario_id="scen-cart-swap",
        intent_id=intent.id,
        actor_session_id=verified_session_id,
        use_ai=use_ai,
    )

    return {
        "intent": intent_to_schema(intent).model_dump(),
        "normal_purchase": normal,
        "runs": [
            _run_to_out(db, prompt_inj).model_dump(),
            _run_to_out(db, hidden_fee).model_dump(),
            _run_to_out(db, cart_swap).model_dump(),
        ],
    }


@router.post("/demos/reset")
def reset_demo_data_endpoint(
    verified_session_id: str = Depends(require_verified_session),
    x_demo_admin_token: str | None = Header(default=None, alias="X-Demo-Admin-Token"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Clear transactional demo runs/checkouts/intents scoped strictly to the verified session.
    In production environments, requires an explicit DEMO_ADMIN_TOKEN header.
    """
    cfg = get_settings()
    if cfg.app_env.lower() == "production":
        admin_tok = cfg.demo_admin_token.strip()
        if not admin_tok or not x_demo_admin_token or not hmac.compare_digest(x_demo_admin_token, admin_tok):
            raise forbidden(
                "DEMO_RESET_FORBIDDEN",
                "Demo reset is disabled in production without valid X-Demo-Admin-Token.",
            )

    session_intent_ids = (
        db.execute(select(PurchaseIntent.id).where(PurchaseIntent.session_id == verified_session_id))
        .scalars()
        .all()
    )
    session_run_ids = (
        db.execute(select(AttackRun.id).where(AttackRun.session_id == verified_session_id))
        .scalars()
        .all()
    )
    session_checkout_ids = (
        db.execute(select(CheckoutSession.id).where(CheckoutSession.session_id == verified_session_id))
        .scalars()
        .all()
    )
    session_cart_ids = (
        db.execute(select(Cart.id).where(Cart.intent_id.in_(session_intent_ids)))
        .scalars()
        .all()
        if session_intent_ids
        else []
    )

    if session_run_ids:
        db.execute(delete(AuditEvent).where(AuditEvent.run_id.in_(session_run_ids)))
        db.execute(delete(AgentAction).where(AgentAction.run_id.in_(session_run_ids)))
        db.execute(delete(SecurityDecision).where(SecurityDecision.run_id.in_(session_run_ids)))
    if session_checkout_ids:
        db.execute(delete(AuditEvent).where(AuditEvent.checkout_id.in_(session_checkout_ids)))
        db.execute(delete(PaymentTransaction).where(PaymentTransaction.checkout_id.in_(session_checkout_ids)))
        db.execute(delete(SecurityDecision).where(SecurityDecision.checkout_id.in_(session_checkout_ids)))
        db.execute(delete(CheckoutSession).where(CheckoutSession.id.in_(session_checkout_ids)))
    if session_run_ids:
        db.execute(delete(AttackRun).where(AttackRun.id.in_(session_run_ids)))
    if session_cart_ids:
        db.execute(delete(CartItem).where(CartItem.cart_id.in_(session_cart_ids)))
        db.execute(delete(Cart).where(Cart.id.in_(session_cart_ids)))
    if session_intent_ids:
        db.execute(delete(AuditEvent).where(AuditEvent.correlation_id.in_(session_intent_ids)))
        db.execute(delete(IntentApproval).where(IntentApproval.intent_id.in_(session_intent_ids)))
        db.execute(delete(PurchaseIntent).where(PurchaseIntent.id.in_(session_intent_ids)))

    db.commit()
    counts = seed_database(db)
    return {
        "status": "reset_complete",
        "scope": "session",
        "session_id": verified_session_id,
        "seeded": counts,
    }
