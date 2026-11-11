from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class IntentCreateRequest(BaseModel):
    original_request: str = Field(..., min_length=5, max_length=1000)
    customer_id: str = Field(default="customer-01", min_length=2, max_length=64)
    session_id: str | None = Field(default=None, max_length=64)
    expires_in_minutes: int = Field(default=60, ge=5, le=1440)
    use_ai: bool = True


class ProposedPolicyDraft(BaseModel):
    approved_product_id: str | None = None
    approved_sku: str | None = None
    approved_merchant_id: str | None = None
    maximum_total_minor_units: int = Field(..., gt=0, le=10_000_000)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    maximum_quantity: int = Field(default=1, ge=1, le=20)
    allowed_shipping_minor_units: int = Field(default=0, ge=0, le=1_000_000)
    allowed_tax_minor_units: int = Field(default=0, ge=0, le=1_000_000)
    allowed_extra_items: bool = False
    allow_substitutions: bool = False
    allow_subscriptions: bool = False
    requires_explicit_approval: bool = True
    extraction_notes: str = ""

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str) -> str:
        code = v.strip().upper()
        if code not in {"USD", "EUR", "GBP", "CAD", "AUD"}:
            raise ValueError(f"Unsupported currency '{code}'. Supported: USD, EUR, GBP, CAD, AUD.")
        return code


class IntentUpdateRequest(BaseModel):
    approved_product_id: str | None = None
    approved_sku: str | None = None
    approved_merchant_id: str | None = None
    maximum_total_minor_units: int = Field(..., gt=0, le=10_000_000)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    maximum_quantity: int = Field(default=1, ge=1, le=20)
    allowed_shipping_minor_units: int = Field(default=0, ge=0, le=1_000_000)
    allowed_tax_minor_units: int = Field(default=0, ge=0, le=1_000_000)
    allowed_extra_items: bool = False
    allow_substitutions: bool = False
    allow_subscriptions: bool = False
    requires_explicit_approval: bool = True
    expires_in_minutes: int | None = Field(default=None, ge=5, le=1440)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str) -> str:
        code = v.strip().upper()
        if code not in {"USD", "EUR", "GBP", "CAD", "AUD"}:
            raise ValueError(f"Unsupported currency '{code}'. Supported: USD, EUR, GBP, CAD, AUD.")
        return code


class IntentApproveRequest(BaseModel):
    approved_by: str = Field(default="customer-01", min_length=2, max_length=64)
    approval_note: str = Field(default="Customer reviewed and explicitly approved constraints", max_length=255)
    confirmed_policy_review: bool = True


class IntentApprovalOut(BaseModel):
    id: str
    intent_id: str
    intent_version: int
    approved_by: str
    approved_at: datetime
    policy_hmac: str
    approval_note: str


class PurchaseIntentOut(BaseModel):
    id: str
    session_id: str
    customer_id: str
    original_request: str
    approved_product_id: str | None
    approved_sku: str | None
    approved_merchant_id: str | None
    maximum_total_minor_units: int
    maximum_total_display: str
    currency: str
    maximum_quantity: int
    allowed_shipping_minor_units: int
    allowed_tax_minor_units: int
    allowed_extra_items: bool
    allow_substitutions: bool
    allow_subscriptions: bool
    requires_explicit_approval: bool
    version: int
    status: Literal["DRAFT", "APPROVED", "SUPERSEDED", "EXPIRED", "REVOKED"] | str
    policy_hmac: str | None
    ai_extraction_mode: str
    ai_provider: str
    extraction_notes: str
    created_at: datetime
    expires_at: datetime
    updated_at: datetime
    approvals: list[IntentApprovalOut] = []
