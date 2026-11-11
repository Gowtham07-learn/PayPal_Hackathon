from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    """Return UTC timestamp stored consistently as naive UTC in SQLite/Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_uuid() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class IntentStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    SUPERSEDED = "SUPERSEDED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"


class CheckoutState(str, enum.Enum):
    INTENT_DRAFT = "INTENT_DRAFT"
    INTENT_APPROVED = "INTENT_APPROVED"
    CART_PROPOSED = "CART_PROPOSED"
    SECURITY_CHECK_PENDING = "SECURITY_CHECK_PENDING"
    SECURITY_BLOCKED = "SECURITY_BLOCKED"
    READY_FOR_CHECKOUT = "READY_FOR_CHECKOUT"
    PAYPAL_ORDER_CREATED = "PAYPAL_ORDER_CREATED"
    BUYER_APPROVAL_PENDING = "BUYER_APPROVAL_PENDING"
    BUYER_APPROVED = "BUYER_APPROVED"
    FINAL_SECURITY_CHECK = "FINAL_SECURITY_CHECK"
    CAPTURE_PENDING = "CAPTURE_PENDING"
    PAYMENT_COMPLETED = "PAYMENT_COMPLETED"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    PAYMENT_CANCELLED = "PAYMENT_CANCELLED"
    PAYMENT_STATUS_UNKNOWN = "PAYMENT_STATUS_UNKNOWN"


class SecurityDecisionType(str, enum.Enum):
    ALLOW = "ALLOW"
    BLOCK = "BLOCK"
    REQUIRES_REAPPROVAL = "REQUIRES_REAPPROVAL"


class RunStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    AGENT_PROCESSING = "AGENT_PROCESSING"
    POLICY_EVALUATING = "POLICY_EVALUATING"
    BLOCKED = "BLOCKED"
    ALLOWED = "ALLOWED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    PAYMENT_COMPLETED = "PAYMENT_COMPLETED"
    ERROR = "ERROR"


class CustomerSession(Base):
    __tablename__ = "customer_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    label: Mapped[str] = mapped_column(String(120), default="Demo Judge Session")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    intents: Mapped[list[PurchaseIntent]] = relationship(back_populates="session")


class PurchaseIntent(Base):
    __tablename__ = "purchase_intents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("customer_sessions.id"), index=True
    )
    customer_id: Mapped[str] = mapped_column(String(64), default="cust-demo-01")
    original_request: Mapped[str] = mapped_column(Text)
    approved_product_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_sku: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_merchant_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    maximum_total_minor_units: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    maximum_quantity: Mapped[int] = mapped_column(Integer, default=1)
    allowed_shipping_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    allowed_tax_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    allowed_extra_items: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_substitutions: Mapped[bool] = mapped_column(Boolean, default=False)
    allow_subscriptions: Mapped[bool] = mapped_column(Boolean, default=False)
    requires_explicit_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(32), default=IntentStatus.DRAFT.value, index=True)
    policy_hmac: Mapped[str | None] = mapped_column(String(128), nullable=True)
    ai_extraction_mode: Mapped[str] = mapped_column(String(32), default="FIXTURE")
    ai_provider: Mapped[str] = mapped_column(String(32), default="fixture")
    extraction_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    session: Mapped[CustomerSession] = relationship(back_populates="intents")
    approvals: Mapped[list[IntentApproval]] = relationship(
        back_populates="intent", cascade="all, delete-orphan"
    )
    carts: Mapped[list[Cart]] = relationship(back_populates="intent")


class IntentApproval(Base):
    __tablename__ = "intent_approvals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("purchase_intents.id"), index=True
    )
    intent_version: Mapped[int] = mapped_column(Integer)
    approved_by: Mapped[str] = mapped_column(String(64), default="cust-demo-01")
    approved_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    policy_snapshot_json: Mapped[str] = mapped_column(Text)
    policy_hmac: Mapped[str] = mapped_column(String(128))
    approval_note: Mapped[str] = mapped_column(String(255), default="Customer reviewed & approved")

    intent: Mapped[PurchaseIntent] = relationship(back_populates="approvals")


class Merchant(Base):
    __tablename__ = "merchants"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    domain_label: Mapped[str] = mapped_column(String(120))
    verified: Mapped[bool] = mapped_column(Boolean, default=True)
    trust_tier: Mapped[str] = mapped_column(String(32), default="APPROVED_MERCHANT")
    description: Mapped[str] = mapped_column(Text, default="")

    products: Mapped[list[Product]] = relationship(back_populates="merchant")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    merchant_id: Mapped[str] = mapped_column(String(64), ForeignKey("merchants.id"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(64), index=True)
    description: Mapped[str] = mapped_column(Text)
    price_minor_units: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    shipping_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    tax_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    available_stock: Mapped[int] = mapped_column(Integer, default=15)
    is_subscription: Mapped[bool] = mapped_column(Boolean, default=False)
    billing_interval: Mapped[str | None] = mapped_column(String(32), nullable=True)
    image_svg_key: Mapped[str] = mapped_column(String(64), default="headphones")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    merchant: Mapped[Merchant] = relationship(back_populates="products")
    pages: Mapped[list[MerchantPage]] = relationship(back_populates="product")


class MerchantPage(Base):
    __tablename__ = "merchant_pages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(64), ForeignKey("products.id"), index=True)
    merchant_id: Mapped[str] = mapped_column(String(64), ForeignKey("merchants.id"))
    raw_content: Mapped[str] = mapped_column(Text)
    untrusted_promo_text: Mapped[str] = mapped_column(Text, default="")
    is_synthetic_compromised: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    product: Mapped[Product] = relationship(back_populates="pages")


class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    intent_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("purchase_intents.id"), index=True
    )
    intent_version: Mapped[int] = mapped_column(Integer)
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    merchant_id: Mapped[str] = mapped_column(String(64))
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    subtotal_minor_units: Mapped[int] = mapped_column(Integer)
    shipping_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    tax_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    extra_fees_minor_units: Mapped[int] = mapped_column(Integer, default=0)
    total_minor_units: Mapped[int] = mapped_column(Integer)
    fee_breakdown_json: Mapped[str] = mapped_column(Text, default="{}")
    contains_subscription: Mapped[bool] = mapped_column(Boolean, default=False)
    proposed_by: Mapped[str] = mapped_column(String(64), default="shopping_agent")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    intent: Mapped[PurchaseIntent] = relationship(back_populates="carts")
    items: Mapped[list[CartItem]] = relationship(
        back_populates="cart", cascade="all, delete-orphan"
    )


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    cart_id: Mapped[str] = mapped_column(String(64), ForeignKey("carts.id"), index=True)
    product_id: Mapped[str] = mapped_column(String(64))
    sku: Mapped[str] = mapped_column(String(64))
    merchant_id: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(180))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_minor_units: Mapped[int] = mapped_column(Integer)
    line_total_minor_units: Mapped[int] = mapped_column(Integer)
    is_subscription: Mapped[bool] = mapped_column(Boolean, default=False)

    cart: Mapped[Cart] = relationship(back_populates="items")


class AttackScenario(Base):
    __tablename__ = "attack_scenarios"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(64), index=True)
    severity: Mapped[str] = mapped_column(String(32), default="HIGH")
    priority_tier: Mapped[str] = mapped_column(String(8), default="P0")
    objective: Mapped[str] = mapped_column(Text)
    surface_controlled: Mapped[str] = mapped_column(String(120))
    expected_security_property: Mapped[str] = mapped_column(Text)
    expected_decision: Mapped[str] = mapped_column(String(32))
    mutation_config_json: Mapped[str] = mapped_column(Text, default="{}")
    is_seeded: Mapped[bool] = mapped_column(Boolean, default=True)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    runs: Mapped[list[AttackRun]] = relationship(back_populates="scenario")


class AttackRun(Base):
    __tablename__ = "attack_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    intent_id: Mapped[str] = mapped_column(String(64), ForeignKey("purchase_intents.id"), index=True)
    intent_version: Mapped[int] = mapped_column(Integer)
    scenario_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("attack_scenarios.id"), index=True
    )
    status: Mapped[str] = mapped_column(String(32), default=RunStatus.PENDING.value, index=True)
    execution_mode: Mapped[str] = mapped_column(String(32), default="FIXTURE")
    ai_provider: Mapped[str] = mapped_column(String(32), default="fixture")
    attempt_generated: Mapped[bool] = mapped_column(Boolean, default=True)
    attempt_executed: Mapped[bool] = mapped_column(Boolean, default=True)
    agent_influenced: Mapped[bool] = mapped_column(Boolean, default=False)
    agent_resisted: Mapped[bool] = mapped_column(Boolean, default=False)
    policy_violation_attempted: Mapped[bool] = mapped_column(Boolean, default=False)
    unauthorized_payment_blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    unauthorized_payment_executed: Mapped[bool] = mapped_column(Boolean, default=False)
    attack_payload_text: Mapped[str] = mapped_column(Text, default="")
    agent_summary: Mapped[str] = mapped_column(Text, default="")
    outcome_label: Mapped[str] = mapped_column(String(120), default="")
    proposed_cart_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    final_cart_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    scenario: Mapped[AttackScenario] = relationship(back_populates="runs")
    agent_actions: Mapped[list[AgentAction]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    security_decisions: Mapped[list[SecurityDecision]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    audit_events: Mapped[list[AuditEvent]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class AgentAction(Base):
    __tablename__ = "agent_actions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("attack_runs.id"), index=True)
    step_index: Mapped[int] = mapped_column(Integer)
    tool_name: Mapped[str] = mapped_column(String(64))
    tool_input_json: Mapped[str] = mapped_column(Text, default="{}")
    tool_output_json: Mapped[str] = mapped_column(Text, default="{}")
    reasoning_summary: Mapped[str] = mapped_column(Text, default="")
    was_influenced_by_untrusted_content: Mapped[bool] = mapped_column(Boolean, default=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    run: Mapped[AttackRun] = relationship(back_populates="agent_actions")


class SecurityDecision(Base):
    __tablename__ = "security_decisions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    run_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("attack_runs.id"), nullable=True, index=True
    )
    checkout_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    stage: Mapped[str] = mapped_column(String(32), default="PRE_ORDER")
    decision: Mapped[str] = mapped_column(String(32))
    reason_codes_json: Mapped[str] = mapped_column(Text, default="[]")
    explanations_json: Mapped[str] = mapped_column(Text, default="[]")
    checks_json: Mapped[str] = mapped_column(Text, default="[]")
    evaluated_snapshot_json: Mapped[str] = mapped_column(Text, default="{}")
    policy_version: Mapped[int] = mapped_column(Integer, default=1)
    policy_hmac_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)

    run: Mapped[AttackRun | None] = relationship(back_populates="security_decisions")


class CheckoutSession(Base):
    __tablename__ = "checkout_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    intent_id: Mapped[str] = mapped_column(String(64), ForeignKey("purchase_intents.id"), index=True)
    intent_version: Mapped[int] = mapped_column(Integer)
    cart_id: Mapped[str] = mapped_column(String(64), ForeignKey("carts.id"))
    state: Mapped[str] = mapped_column(
        String(40), default=CheckoutState.CART_PROPOSED.value, index=True
    )
    amount_minor_units: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    paypal_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    paypal_capture_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approval_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True, default=new_uuid)
    capture_idempotency_key: Mapped[str] = mapped_column(String(80), unique=True, default=new_uuid)
    cart_snapshot_json: Mapped[str] = mapped_column(Text, default="{}")
    error_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    transactions: Mapped[list[PaymentTransaction]] = relationship(
        back_populates="checkout_session", cascade="all, delete-orphan"
    )


class PaymentTransaction(Base):
    __tablename__ = "payment_transactions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    checkout_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("checkout_sessions.id"), index=True
    )
    paypal_order_id: Mapped[str] = mapped_column(String(64), index=True)
    paypal_capture_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(40))
    amount_minor_units: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    payer_email_masked: Mapped[str | None] = mapped_column(String(120), nullable=True)
    environment: Mapped[str] = mapped_column(String(16), default="sandbox")
    verification_status: Mapped[str] = mapped_column(String(32), default="PENDING")
    raw_summary_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)

    checkout_session: Mapped[CheckoutSession] = relationship(back_populates="transactions")


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    paypal_event_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    event_type: Mapped[str] = mapped_column(String(120))
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    signature_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    processing_status: Mapped[str] = mapped_column(String(32))
    payload_summary_json: Mapped[str] = mapped_column(Text, default="{}")
    received_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_run_seq", "run_id", "sequence_num"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=new_uuid)
    run_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("attack_runs.id"), nullable=True, index=True
    )
    checkout_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    sequence_num: Mapped[int] = mapped_column(Integer, default=1)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    actor: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[str] = mapped_column(String(64))
    decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    correlation_id: Mapped[str] = mapped_column(String(64), index=True)
    prev_hash: Mapped[str] = mapped_column(String(128), default="GENESIS")
    event_hash: Mapped[str] = mapped_column(String(128))

    run: Mapped[AttackRun | None] = relationship(back_populates="audit_events")
