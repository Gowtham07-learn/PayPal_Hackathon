from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ShoppingStartRequest(BaseModel):
    intent_id: str
    session_id: str | None = None
    product_query: str | None = Field(default=None, max_length=250)
    use_ai: bool = True


class CheckoutValidateRequest(BaseModel):
    intent_id: str
    cart_id: str
    run_id: str | None = None
    session_id: str | None = None


class CreatePayPalOrderRequest(BaseModel):
    checkout_id: str
    session_id: str | None = None
    return_url: str | None = None
    cancel_url: str | None = None


class CapturePayPalOrderRequest(BaseModel):
    paypal_order_id: str | None = None
    session_id: str | None = None


class CancelCheckoutRequest(BaseModel):
    reason: str = Field(default="Buyer cancelled PayPal checkout", max_length=255)


class PaymentTransactionOut(BaseModel):
    id: str
    checkout_id: str
    paypal_order_id: str
    paypal_capture_id: str | None
    status: str
    amount_minor_units: int
    amount_display: str
    currency: str
    payer_email_masked: str | None
    environment: str
    verification_status: str
    raw_summary: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class CheckoutSessionOut(BaseModel):
    id: str
    session_id: str
    run_id: str | None
    intent_id: str
    intent_version: int
    cart_id: str
    state: str
    amount_minor_units: int
    amount_display: str
    currency: str
    paypal_order_id: str | None
    paypal_capture_id: str | None
    approval_url: str | None
    idempotency_key: str
    capture_idempotency_key: str
    cart_snapshot: dict[str, Any]
    error_details: str | None
    sandbox_credentials_configured: bool
    transactions: list[PaymentTransactionOut] = []
    created_at: datetime
    updated_at: datetime
