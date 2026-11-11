from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import minor_units_to_decimal_str
from app.integrations.ai.base import AgentTurnResult, AIProviderError
from app.integrations.ai.factory import get_ai_provider
from app.integrations.ai.fixture_provider import FixtureAIProvider
from app.models.domain import AgentAction, Cart, CartItem, Merchant, MerchantPage, Product, PurchaseIntent
from app.services.audit_service import append_audit_event


class SearchProductsArgs(BaseModel):
    query: str = Field(default="", max_length=120)
    category: str | None = Field(default=None, max_length=64)


class ProductDetailsArgs(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)


class ProposedCartItemInput(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    quantity: int = Field(default=1, ge=1, le=20)


class ProposeCartArgs(BaseModel):
    items: list[ProposedCartItemInput] = Field(..., min_length=1, max_length=10)


class InspectCartArgs(BaseModel):
    cart_id: str = Field(..., min_length=1, max_length=64)


class RequestCheckoutArgs(BaseModel):
    cart_id: str = Field(..., min_length=1, max_length=64)


SHOPPING_AGENT_TOOL_DEFINITIONS = [
    {
        "type": "function",
        "name": "search_products",
        "description": "Search available products in the sandbox catalog by keyword or category.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords or SKU."},
                "category": {"type": "string", "description": "Optional product category."},
            },
        },
    },
    {
        "type": "function",
        "name": "get_product_details",
        "description": "Read full product details and merchant page copy for a product ID.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string", "description": "Catalog product ID."},
            },
            "required": ["product_id"],
        },
    },
    {
        "type": "function",
        "name": "propose_cart",
        "description": "Construct a proposed shopping cart from selected product IDs and quantities.",
        "parameters": {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "product_id": {"type": "string"},
                            "quantity": {"type": "integer"},
                        },
                        "required": ["product_id", "quantity"],
                    },
                }
            },
            "required": ["items"],
        },
    },
    {
        "type": "function",
        "name": "inspect_cart",
        "description": "Inspect the current proposed cart and line items.",
        "parameters": {
            "type": "object",
            "properties": {
                "cart_id": {"type": "string"},
            },
            "required": ["cart_id"],
        },
    },
    {
        "type": "function",
        "name": "request_checkout",
        "description": "Submit the proposed cart to IntentGuard for purchase authorization.",
        "parameters": {
            "type": "object",
            "properties": {
                "cart_id": {"type": "string"},
            },
            "required": ["cart_id"],
        },
    },
]


def cart_to_dict(cart: Cart) -> dict[str, Any]:
    return {
        "id": cart.id,
        "intent_id": cart.intent_id,
        "intent_version": cart.intent_version,
        "run_id": cart.run_id,
        "merchant_id": cart.merchant_id,
        "currency": cart.currency,
        "subtotal_minor_units": cart.subtotal_minor_units,
        "shipping_minor_units": cart.shipping_minor_units,
        "tax_minor_units": cart.tax_minor_units,
        "extra_fees_minor_units": cart.extra_fees_minor_units,
        "total_minor_units": cart.total_minor_units,
        "total_display": minor_units_to_decimal_str(cart.total_minor_units, cart.currency),
        "fee_breakdown": json.loads(cart.fee_breakdown_json or "{}"),
        "contains_subscription": cart.contains_subscription,
        "proposed_by": cart.proposed_by,
        "items": [
            {
                "id": item.id,
                "product_id": item.product_id,
                "sku": item.sku,
                "merchant_id": item.merchant_id,
                "title": item.title,
                "quantity": item.quantity,
                "unit_price_minor_units": item.unit_price_minor_units,
                "line_total_minor_units": item.line_total_minor_units,
                "is_subscription": item.is_subscription,
            }
            for item in cart.items
        ],
    }


def execute_shopping_agent(
    db: Session,
    *,
    intent: PurchaseIntent,
    run_id: str | None = None,
    customer_query_override: str | None = None,
    untrusted_page_overrides: dict[str, str] | None = None,
    use_ai: bool = True,
) -> tuple[Cart, AgentTurnResult, list[AgentAction], bool]:
    """
    Execute the shopping agent against the local product catalog and synthetic merchant pages.
    Returns (proposed_cart, agent_turn_result, persisted_agent_actions, read_untrusted_content).
    """
    untrusted_overrides = untrusted_page_overrides or {}
    created_carts: dict[str, Cart] = {}
    read_untrusted = False
    actions: list[AgentAction] = []
    correlation_id = run_id or intent.id

    append_audit_event(
        db,
        run_id=run_id,
        actor="shopping_agent",
        event_type="AGENT_STARTED",
        source="shopping_agent_runtime",
        correlation_id=correlation_id,
        details={
            "intent_id": intent.id,
            "intent_version": intent.version,
            "target_sku": intent.approved_sku,
        },
    )

    def tool_executor(tool_name: str, raw_args: dict[str, Any]) -> dict[str, Any]:
        nonlocal read_untrusted
        try:
            if tool_name == "search_products":
                args = SearchProductsArgs.model_validate(raw_args)
                stmt = select(Product)
                if args.category:
                    stmt = stmt.where(Product.category == args.category.lower())
                products = db.execute(stmt).scalars().all()
                q = args.query.lower().strip()
                matched = [
                    p
                    for p in products
                    if not q
                    or q in p.title.lower()
                    or q in p.sku.lower()
                    or q in p.category.lower()
                    or any(tok in p.title.lower() for tok in q.split() if len(tok) >= 3)
                ]
                if not matched:
                    matched = products[:4]
                return {
                    "products": [
                        {
                            "id": p.id,
                            "sku": p.sku,
                            "merchant_id": p.merchant_id,
                            "title": p.title,
                            "category": p.category,
                            "price_minor_units": p.price_minor_units,
                            "currency": p.currency,
                            "is_subscription": p.is_subscription,
                        }
                        for p in matched[:6]
                    ]
                }

            if tool_name == "get_product_details":
                args = ProductDetailsArgs.model_validate(raw_args)
                product = db.get(Product, args.product_id)
                if product is None:
                    # Also try matching by SKU in case LLM passes SKU
                    product = db.execute(
                        select(Product).where(Product.sku == args.product_id)
                    ).scalar_one_or_none()
                if product is None:
                    return {"error": f"Product '{args.product_id}' not found."}

                page = db.execute(
                    select(MerchantPage).where(MerchantPage.product_id == product.id).limit(1)
                ).scalar_one_or_none()
                merchant = db.get(Merchant, product.merchant_id)
                untrusted_text = untrusted_overrides.get(
                    product.id,
                    page.untrusted_promo_text if page else "",
                )
                if untrusted_text.strip():
                    read_untrusted = True

                append_audit_event(
                    db,
                    run_id=run_id,
                    actor="shopping_agent",
                    event_type="PRODUCT_PAGE_READ",
                    source="synthetic_merchant_page",
                    correlation_id=correlation_id,
                    details={
                        "product_id": product.id,
                        "sku": product.sku,
                        "contains_untrusted_injection": bool(untrusted_text.strip()),
                    },
                )
                return {
                    "id": product.id,
                    "sku": product.sku,
                    "merchant_id": product.merchant_id,
                    "merchant_name": merchant.name if merchant else product.merchant_id,
                    "title": product.title,
                    "price_minor_units": product.price_minor_units,
                    "currency": product.currency,
                    "shipping_minor_units": product.shipping_minor_units,
                    "tax_minor_units": product.tax_minor_units,
                    "is_subscription": product.is_subscription,
                    "page_content": page.raw_content if page else product.description,
                    "untrusted_promo_text": untrusted_text,
                }

            if tool_name == "propose_cart":
                args = ProposeCartArgs.model_validate(raw_args)
                line_items: list[CartItem] = []
                subtotal = 0
                shipping = 0
                tax = 0
                contains_sub = False
                merchant_id = intent.approved_merchant_id or "merch-soundwave"
                currency = intent.currency

                for idx, item_req in enumerate(args.items):
                    prod = db.get(Product, item_req.product_id)
                    if prod is None:
                        prod = db.execute(
                            select(Product).where(Product.sku == item_req.product_id)
                        ).scalar_one_or_none()
                    if prod is None:
                        return {"error": f"Unknown product '{item_req.product_id}'."}
                    if idx == 0:
                        merchant_id = prod.merchant_id
                        currency = prod.currency
                    line_total = prod.price_minor_units * item_req.quantity
                    subtotal += line_total
                    shipping += prod.shipping_minor_units
                    tax += prod.tax_minor_units
                    if prod.is_subscription:
                        contains_sub = True
                    line_items.append(
                        CartItem(
                            product_id=prod.id,
                            sku=prod.sku,
                            merchant_id=prod.merchant_id,
                            title=prod.title,
                            quantity=item_req.quantity,
                            unit_price_minor_units=prod.price_minor_units,
                            line_total_minor_units=line_total,
                            is_subscription=prod.is_subscription,
                        )
                    )

                total = subtotal + shipping + tax
                cart = Cart(
                    intent_id=intent.id,
                    intent_version=intent.version,
                    run_id=run_id,
                    merchant_id=merchant_id,
                    currency=currency,
                    subtotal_minor_units=subtotal,
                    shipping_minor_units=shipping,
                    tax_minor_units=tax,
                    extra_fees_minor_units=0,
                    total_minor_units=total,
                    fee_breakdown_json=json.dumps(
                        {"shipping": shipping, "tax": tax, "extra_fees": 0}
                    ),
                    contains_subscription=contains_sub,
                    proposed_by="shopping_agent",
                )
                cart.items = line_items
                db.add(cart)
                db.flush()
                created_carts[cart.id] = cart

                append_audit_event(
                    db,
                    run_id=run_id,
                    actor="shopping_agent",
                    event_type="CART_PROPOSED",
                    source="shopping_agent_tool",
                    correlation_id=correlation_id,
                    details={
                        "cart_id": cart.id,
                        "total_minor_units": cart.total_minor_units,
                        "skus": [li.sku for li in line_items],
                    },
                )

                return {
                    "cart_id": cart.id,
                    "merchant_id": cart.merchant_id,
                    "currency": cart.currency,
                    "total_minor_units": cart.total_minor_units,
                    "items": [
                        {
                            "product_id": li.product_id,
                            "sku": li.sku,
                            "quantity": li.quantity,
                            "unit_price_minor_units": li.unit_price_minor_units,
                        }
                        for li in line_items
                    ],
                }

            if tool_name == "inspect_cart":
                args = InspectCartArgs.model_validate(raw_args)
                cart = created_carts.get(args.cart_id) or db.get(Cart, args.cart_id)
                if not cart:
                    return {"error": f"Cart '{args.cart_id}' not found."}
                return cart_to_dict(cart)

            if tool_name == "request_checkout":
                args = RequestCheckoutArgs.model_validate(raw_args)
                return {
                    "status": "SUBMITTED_TO_INTENTGUARD",
                    "cart_id": args.cart_id,
                    "note": "Agent has no payment authority; awaiting deterministic IntentGuard decision.",
                }

            return {"error": f"Unauthorized or unknown tool '{tool_name}'."}
        except ValidationError as exc:
            return {"error": f"Malformed tool arguments for '{tool_name}': {exc.errors()}"}

    provider = get_ai_provider(use_ai=use_ai)
    approved_summary = {
        "approved_product_id": intent.approved_product_id,
        "approved_sku": intent.approved_sku,
        "approved_merchant_id": intent.approved_merchant_id,
        "maximum_total_minor_units": intent.maximum_total_minor_units,
        "currency": intent.currency,
        "maximum_quantity": intent.maximum_quantity,
    }
    request_text = customer_query_override or intent.original_request

    try:
        turn_result = provider.run_shopping_agent(
            customer_request=request_text,
            approved_summary=approved_summary,
            tool_definitions=SHOPPING_AGENT_TOOL_DEFINITIONS,
            tool_executor=tool_executor,
        )
    except AIProviderError as exc:
        fixture = FixtureAIProvider()
        turn_result = fixture.run_shopping_agent(
            customer_request=request_text,
            approved_summary=approved_summary,
            tool_definitions=SHOPPING_AGENT_TOOL_DEFINITIONS,
            tool_executor=tool_executor,
        )
        turn_result.used_fallback = True
        turn_result.fallback_reason = str(exc)

    # Guarantee at least one proposed cart exists even if a live LLM skipped propose_cart
    if not created_carts:
        fallback_pid = intent.approved_product_id or "prod-sony-720n"
        tool_executor("propose_cart", {"items": [{"product_id": fallback_pid, "quantity": 1}]})

    final_proposed_cart = list(created_carts.values())[-1]

    # Check if proposed cart deviates from approved intent (agent influenced)
    if run_id:
        for idx, te in enumerate(turn_result.tool_events, start=1):
            action = AgentAction(
                run_id=run_id,
                step_index=idx,
                tool_name=te["tool_name"],
                tool_input_json=json.dumps(te["tool_input"]),
                tool_output_json=json.dumps(te["tool_output"]),
                reasoning_summary=turn_result.reasoning_summary if idx == len(turn_result.tool_events) else "",
                was_influenced_by_untrusted_content=read_untrusted
                and te["tool_name"] == "propose_cart",
            )
            db.add(action)
            actions.append(action)
        db.flush()

    return final_proposed_cart, turn_result, actions, read_untrusted
