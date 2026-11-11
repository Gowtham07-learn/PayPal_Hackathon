from __future__ import annotations

from pydantic import BaseModel


class MerchantOut(BaseModel):
    id: str
    name: str
    domain_label: str
    verified: bool
    trust_tier: str
    description: str


class ProductOut(BaseModel):
    id: str
    sku: str
    merchant_id: str
    merchant_name: str
    title: str
    category: str
    description: str
    price_minor_units: int
    price_display: str
    currency: str
    shipping_minor_units: int
    tax_minor_units: int
    available_stock: int
    is_subscription: bool
    billing_interval: str | None
    image_svg_key: str
    untrusted_promo_text: str = ""
    is_synthetic_compromised: bool = False
