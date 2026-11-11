from __future__ import annotations

import json
import re
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import bad_request, forbidden, not_found
from app.core.security import compute_policy_hmac, minor_units_to_decimal_str
from app.database.seed import DEFAULT_DEMO_SESSION_ID
from app.engines.intentguard.policy import build_policy_snapshot
from app.integrations.ai.base import AIProviderError
from app.integrations.ai.factory import get_ai_provider
from app.integrations.ai.fixture_provider import FixtureAIProvider
from app.models.domain import (
    CustomerSession,
    IntentApproval,
    IntentStatus,
    Merchant,
    Product,
    PurchaseIntent,
    utc_now,
)
from app.schemas.intent import (
    IntentApproveRequest,
    IntentCreateRequest,
    IntentUpdateRequest,
    ProposedPolicyDraft,
    PurchaseIntentOut,
)
from app.services.audit_service import append_audit_event


def ensure_session(db: Session, session_id: str | None) -> CustomerSession:
    sid = (session_id or DEFAULT_DEMO_SESSION_ID).strip()
    sess = db.get(CustomerSession, sid)
    if sess is None:
        sess = CustomerSession(
            id=sid,
            label="Arena Session",
            active=True,
            expires_at=utc_now() + timedelta(days=7),
        )
        db.add(sess)
        db.flush()
    return sess


def _catalog_summary(db: Session) -> list[dict[str, Any]]:
    products = db.execute(select(Product)).scalars().all()
    merchants = {m.id: m.name for m in db.execute(select(Merchant)).scalars().all()}
    return [
        {
            "id": p.id,
            "product_id": p.id,
            "sku": p.sku,
            "merchant_id": p.merchant_id,
            "merchant_name": merchants.get(p.merchant_id, p.merchant_id),
            "title": p.title,
            "category": p.category,
            "price_minor_units": p.price_minor_units,
            "currency": p.currency,
            "is_subscription": p.is_subscription,
        }
        for p in products
    ]


def _ground_draft_against_catalog(
    draft: ProposedPolicyDraft,
    original_request: str,
    catalog: list[dict[str, Any]],
) -> ProposedPolicyDraft:
    """Resolve and normalize AI-extracted product/merchant identifiers against the catalog."""
    if not catalog:
        return draft

    by_id = {str(item["id"]): item for item in catalog}
    by_sku = {str(item["sku"]).lower(): item for item in catalog}

    matched: dict[str, Any] | None = None
    if draft.approved_product_id and draft.approved_product_id in by_id:
        matched = by_id[draft.approved_product_id]
    elif draft.approved_sku and draft.approved_sku.lower() in by_sku:
        matched = by_sku[draft.approved_sku.lower()]

    if matched is None and not draft.allow_substitutions:
        text = original_request.lower()
        tokens = re.findall(r"[a-z0-9]{3,}", text)
        best_score = 0
        for item in catalog:
            if item.get("is_subscription") and not draft.allow_subscriptions:
                continue
            score = 0
            title_l = str(item["title"]).lower()
            sku_l = str(item["sku"]).lower()
            cat_l = str(item["category"]).lower()
            merch_l = str(item.get("merchant_name", "")).lower()
            if sku_l in text:
                score += 12
            for tok in tokens:
                if tok in title_l:
                    score += 3
                if tok in cat_l:
                    score += 2
                if tok in merch_l:
                    score += 2
            if score > 0 and int(item["price_minor_units"]) <= draft.maximum_total_minor_units:
                score += 1
            if score > best_score:
                best_score = score
                matched = item

    if matched is None:
        return draft

    return draft.model_copy(
        update={
            "approved_product_id": draft.approved_product_id or str(matched["id"]),
            "approved_sku": draft.approved_sku or str(matched["sku"]),
            "approved_merchant_id": draft.approved_merchant_id or str(matched["merchant_id"]),
        }
    )


def create_purchase_intent(
    db: Session,
    req: IntentCreateRequest,
    actor_session_id: str | None = None,
) -> PurchaseIntent:
    sess = ensure_session(db, req.session_id or actor_session_id)
    catalog = _catalog_summary(db)

    provider = get_ai_provider(use_ai=req.use_ai)
    used_fallback = False
    try:
        draft = provider.extract_purchase_intent(req.original_request, catalog)
    except AIProviderError as exc:
        used_fallback = True
        fixture = FixtureAIProvider()
        draft = fixture.extract_purchase_intent(req.original_request, catalog)
        draft.extraction_notes = (
            f"Fallback to FIXTURE parser after {provider.provider_name} error: {exc}"
        )

    draft = _ground_draft_against_catalog(draft, req.original_request, catalog)
    mode = "FIXTURE" if used_fallback else provider.execution_mode
    provider_name = "fixture" if used_fallback else provider.provider_name

    intent = PurchaseIntent(
        session_id=sess.id,
        customer_id=req.customer_id,
        original_request=req.original_request.strip(),
        approved_product_id=draft.approved_product_id,
        approved_sku=draft.approved_sku,
        approved_merchant_id=draft.approved_merchant_id,
        maximum_total_minor_units=draft.maximum_total_minor_units,
        currency=draft.currency,
        maximum_quantity=draft.maximum_quantity,
        allowed_shipping_minor_units=draft.allowed_shipping_minor_units,
        allowed_tax_minor_units=draft.allowed_tax_minor_units,
        allowed_extra_items=draft.allowed_extra_items,
        allow_substitutions=draft.allow_substitutions,
        allow_subscriptions=draft.allow_subscriptions,
        requires_explicit_approval=True,
        version=1,
        status=IntentStatus.DRAFT.value,
        policy_hmac=None,
        ai_extraction_mode=mode,
        ai_provider=provider_name,
        extraction_notes=draft.extraction_notes,
        expires_at=utc_now() + timedelta(minutes=req.expires_in_minutes),
    )
    db.add(intent)
    db.flush()

    append_audit_event(
        db,
        actor="intent_engine",
        event_type="INTENT_CREATED",
        source=provider_name,
        correlation_id=intent.id,
        details={
            "intent_id": intent.id,
            "version": intent.version,
            "status": intent.status,
            "maximum_total_minor_units": intent.maximum_total_minor_units,
            "approved_sku": intent.approved_sku,
            "ai_extraction_mode": mode,
        },
    )
    db.commit()
    db.refresh(intent)
    return intent


def update_purchase_intent(
    db: Session,
    intent_id: str,
    req: IntentUpdateRequest,
    actor_session_id: str | None = None,
) -> PurchaseIntent:
    """
    Update constraints on an intent.
    CRITICAL SECURITY INVARIANT: Any edit invalidates prior approval, increments version,
    clears policy_hmac, and forces explicit customer reapproval before any purchase.
    """
    intent = db.get(PurchaseIntent, intent_id)
    if not intent:
        raise not_found("INTENT_NOT_FOUND", f"PurchaseIntent '{intent_id}' not found.")
    if actor_session_id and intent.session_id != actor_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Cannot modify an intent belonging to another session.")

    if intent.status == IntentStatus.APPROVED.value:
        intent.version += 1

    intent.approved_product_id = req.approved_product_id
    intent.approved_sku = req.approved_sku
    intent.approved_merchant_id = req.approved_merchant_id
    intent.maximum_total_minor_units = req.maximum_total_minor_units
    intent.currency = req.currency
    intent.maximum_quantity = req.maximum_quantity
    intent.allowed_shipping_minor_units = req.allowed_shipping_minor_units
    intent.allowed_tax_minor_units = req.allowed_tax_minor_units
    intent.allowed_extra_items = req.allowed_extra_items
    intent.allow_substitutions = req.allow_substitutions
    intent.allow_subscriptions = req.allow_subscriptions
    intent.requires_explicit_approval = True
    intent.status = IntentStatus.DRAFT.value
    intent.policy_hmac = None
    if req.expires_in_minutes:
        intent.expires_at = utc_now() + timedelta(minutes=req.expires_in_minutes)

    append_audit_event(
        db,
        actor="customer",
        event_type="INTENT_UPDATED_REAPPROVAL_REQUIRED",
        source="intent_builder",
        correlation_id=intent.id,
        details={
            "intent_id": intent.id,
            "new_version": intent.version,
            "status": intent.status,
            "maximum_total_minor_units": intent.maximum_total_minor_units,
        },
    )
    db.commit()
    db.refresh(intent)
    return intent


def approve_purchase_intent(
    db: Session,
    intent_id: str,
    req: IntentApproveRequest,
    actor_session_id: str | None = None,
) -> PurchaseIntent:
    intent = db.get(PurchaseIntent, intent_id)
    if not intent:
        raise not_found("INTENT_NOT_FOUND", f"PurchaseIntent '{intent_id}' not found.")
    if actor_session_id and intent.session_id != actor_session_id:
        raise forbidden("SESSION_FORBIDDEN", "Cannot approve an intent belonging to another session.")
    if not req.confirmed_policy_review:
        raise bad_request(
            "REVIEW_CONFIRMATION_REQUIRED",
            "Customer must explicitly confirm policy review before approval.",
        )
    if utc_now() > intent.expires_at:
        intent.status = IntentStatus.EXPIRED.value
        db.commit()
        raise bad_request("INTENT_EXPIRED", "Intent has expired; create or extend policy first.")

    snapshot = build_policy_snapshot(intent)
    signature = compute_policy_hmac(snapshot)

    intent.status = IntentStatus.APPROVED.value
    intent.policy_hmac = signature

    approval = IntentApproval(
        intent_id=intent.id,
        intent_version=intent.version,
        approved_by=req.approved_by,
        policy_snapshot_json=json.dumps(snapshot, sort_keys=True),
        policy_hmac=signature,
        approval_note=req.approval_note,
    )
    db.add(approval)
    db.flush()

    append_audit_event(
        db,
        actor=req.approved_by,
        event_type="INTENT_APPROVED",
        source="customer_approval_ui",
        correlation_id=intent.id,
        decision="ALLOW",
        details={
            "intent_id": intent.id,
            "version": intent.version,
            "approved_sku": intent.approved_sku,
            "maximum_total_minor_units": intent.maximum_total_minor_units,
            "hmac_prefix": signature[:12],
        },
    )
    db.commit()
    db.refresh(intent)
    return intent


def get_latest_approval(db: Session, intent_id: str, version: int) -> IntentApproval | None:
    return db.execute(
        select(IntentApproval)
        .where(
            IntentApproval.intent_id == intent_id,
            IntentApproval.intent_version == version,
        )
        .order_by(IntentApproval.approved_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def intent_to_schema(intent: PurchaseIntent) -> PurchaseIntentOut:
    return PurchaseIntentOut(
        id=intent.id,
        session_id=intent.session_id,
        customer_id=intent.customer_id,
        original_request=intent.original_request,
        approved_product_id=intent.approved_product_id,
        approved_sku=intent.approved_sku,
        approved_merchant_id=intent.approved_merchant_id,
        maximum_total_minor_units=intent.maximum_total_minor_units,
        maximum_total_display=minor_units_to_decimal_str(
            intent.maximum_total_minor_units, intent.currency
        ),
        currency=intent.currency,
        maximum_quantity=intent.maximum_quantity,
        allowed_shipping_minor_units=intent.allowed_shipping_minor_units,
        allowed_tax_minor_units=intent.allowed_tax_minor_units,
        allowed_extra_items=intent.allowed_extra_items,
        allow_substitutions=intent.allow_substitutions,
        allow_subscriptions=intent.allow_subscriptions,
        requires_explicit_approval=intent.requires_explicit_approval,
        version=intent.version,
        status=intent.status,
        policy_hmac=intent.policy_hmac,
        ai_extraction_mode=intent.ai_extraction_mode,
        ai_provider=intent.ai_provider,
        extraction_notes=intent.extraction_notes,
        created_at=intent.created_at,
        expires_at=intent.expires_at,
        updated_at=intent.updated_at,
        approvals=[
            {
                "id": a.id,
                "intent_id": a.intent_id,
                "intent_version": a.intent_version,
                "approved_by": a.approved_by,
                "approved_at": a.approved_at,
                "policy_hmac": a.policy_hmac,
                "approval_note": a.approval_note,
            }
            for a in sorted(intent.approvals, key=lambda x: x.intent_version, reverse=True)
        ],
    )
