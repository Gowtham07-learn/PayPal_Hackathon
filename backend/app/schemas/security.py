from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class PolicyCheckItem(BaseModel):
    check_name: str
    passed: bool
    reason_code: str | None = None
    detail: str


class PolicyEvaluationResult(BaseModel):
    decision: Literal["ALLOW", "BLOCK", "REQUIRES_REAPPROVAL"]
    reason_codes: list[str]
    explanations: list[str]
    checks: list[PolicyCheckItem]
    policy_version: int | None = None
    policy_hmac_verified: bool = False
    evaluated_total_minor_units: int = 0
    currency: str = "USD"
    latency_ms: int = 0


class SecurityDecisionOut(BaseModel):
    id: str
    run_id: str | None
    checkout_id: str | None
    stage: str
    decision: str
    reason_codes: list[str]
    explanations: list[str]
    checks: list[PolicyCheckItem]
    policy_version: int
    policy_hmac_verified: bool
    latency_ms: int
    created_at: datetime


class CartItemOut(BaseModel):
    id: str
    product_id: str
    sku: str
    merchant_id: str
    title: str
    quantity: int
    unit_price_minor_units: int
    line_total_minor_units: int
    is_subscription: bool


class CartOut(BaseModel):
    id: str
    intent_id: str
    intent_version: int
    run_id: str | None
    merchant_id: str
    currency: str
    subtotal_minor_units: int
    shipping_minor_units: int
    tax_minor_units: int
    extra_fees_minor_units: int
    total_minor_units: int
    total_display: str
    fee_breakdown: dict[str, Any] = Field(default_factory=dict)
    contains_subscription: bool
    proposed_by: str
    items: list[CartItemOut] = []
