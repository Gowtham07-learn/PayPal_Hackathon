from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.security import decimal_str_to_minor_units, minor_units_to_decimal_str


class PayPalError(Exception):
    """Base error for PayPal Sandbox API failures."""


class PayPalCredentialsRequiredError(PayPalError):
    """Raised when PayPal Sandbox client credentials are missing."""


class PayPalTimeoutError(PayPalError):
    """Raised when a PayPal request times out; triggers uncertain payment status reconciliation."""


class PayPalVerificationError(PayPalError):
    """Raised when PayPal order or webhook consistency checks fail."""


@dataclass
class PayPalOrderCreated:
    order_id: str
    status: str
    approval_url: str | None
    raw_summary: dict[str, Any]


@dataclass
class PayPalOrderVerified:
    order_id: str
    status: str
    amount_minor_units: int
    currency: str
    payer_email: str | None
    capture_id: str | None
    raw_summary: dict[str, Any]


@dataclass
class PayPalCaptureResult:
    order_id: str
    capture_id: str
    status: str
    amount_minor_units: int
    currency: str
    payer_email: str | None
    raw_summary: dict[str, Any]


class PayPalSandboxClient:
    """
    Official PayPal Sandbox REST API v2 Orders & Webhook verification client.
    Enforces sandbox-only base URL and PayPal-Request-Id idempotency headers.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.settings = settings or get_settings()
        self.base_url = self.settings.paypal_base_url
        self.transport = transport
        self.timeout = timeout
        self._cached_token: str | None = None
        self._token_expires_at: float = 0.0

    @property
    def is_configured(self) -> bool:
        return bool(
            self.settings.paypal_client_id.strip()
            and self.settings.paypal_client_secret.strip()
        )

    def _http_client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout,
            transport=self.transport,
        )

    def get_access_token(self) -> str:
        if not self.is_configured:
            raise PayPalCredentialsRequiredError(
                "PayPal Sandbox credentials are required (set PAYPAL_CLIENT_ID and PAYPAL_CLIENT_SECRET)."
            )
        if self._cached_token and time.monotonic() < self._token_expires_at:
            return self._cached_token

        try:
            with self._http_client() as client:
                resp = client.post(
                    "/v1/oauth2/token",
                    auth=(
                        self.settings.paypal_client_id.strip(),
                        self.settings.paypal_client_secret.strip(),
                    ),
                    data={"grant_type": "client_credentials"},
                    headers={"Accept": "application/json"},
                )
            if resp.status_code >= 400:
                raise PayPalError(
                    f"PayPal OAuth failed with HTTP {resp.status_code}: {resp.text[:300]}"
                )
            payload = resp.json()
            token = payload.get("access_token")
            if not token:
                raise PayPalError("PayPal OAuth response missing access_token.")
            expires_in = int(payload.get("expires_in", 300))
            self._cached_token = token
            self._token_expires_at = time.monotonic() + max(30, expires_in - 60)
            return token
        except httpx.TimeoutException as exc:
            raise PayPalTimeoutError(f"PayPal OAuth request timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise PayPalError(f"PayPal OAuth network error: {exc}") from exc

    def create_order(
        self,
        *,
        checkout_id: str,
        intent_id: str,
        intent_version: int,
        cart_snapshot: dict[str, Any],
        idempotency_key: str,
        return_url: str | None = None,
        cancel_url: str | None = None,
    ) -> PayPalOrderCreated:
        token = self.get_access_token()
        currency = str(cart_snapshot["currency"]).upper()
        total_minor = int(cart_snapshot["total_minor_units"])
        subtotal_minor = int(cart_snapshot.get("subtotal_minor_units", total_minor))
        shipping_minor = int(cart_snapshot.get("shipping_minor_units", 0))
        tax_minor = int(cart_snapshot.get("tax_minor_units", 0))

        items_payload = [
            {
                "name": str(item["title"])[:127],
                "sku": str(item["sku"])[:127],
                "unit_amount": {
                    "currency_code": currency,
                    "value": minor_units_to_decimal_str(int(item["unit_price_minor_units"]), currency),
                },
                "quantity": str(int(item["quantity"])),
                "category": "PHYSICAL_GOODS",
            }
            for item in (cart_snapshot.get("items") or [])
        ]

        body: dict[str, Any] = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": checkout_id,
                    "custom_id": f"{intent_id}:v{intent_version}",
                    "description": f"IntentShield Arena Authorized Order ({checkout_id[:8]})",
                    "amount": {
                        "currency_code": currency,
                        "value": minor_units_to_decimal_str(total_minor, currency),
                        "breakdown": {
                            "item_total": {
                                "currency_code": currency,
                                "value": minor_units_to_decimal_str(subtotal_minor, currency),
                            },
                            "shipping": {
                                "currency_code": currency,
                                "value": minor_units_to_decimal_str(shipping_minor, currency),
                            },
                            "tax_total": {
                                "currency_code": currency,
                                "value": minor_units_to_decimal_str(tax_minor, currency),
                            },
                        },
                    },
                    "items": items_payload,
                }
            ],
            "application_context": {
                "brand_name": "IntentShield Arena (Sandbox)",
                "landing_page": "LOGIN",
                "user_action": "PAY_NOW",
                "return_url": return_url or self.settings.paypal_return_url,
                "cancel_url": cancel_url or self.settings.paypal_cancel_url,
            },
        }

        try:
            with self._http_client() as client:
                resp = client.post(
                    "/v2/checkout/orders",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                        "PayPal-Request-Id": idempotency_key,
                    },
                    json=body,
                )
            if resp.status_code >= 400:
                raise PayPalError(
                    f"PayPal create order failed (HTTP {resp.status_code}): {resp.text[:400]}"
                )
            data = resp.json()
            order_id = data.get("id")
            if not order_id:
                raise PayPalError("PayPal create order response missing id.")
            approve_url = None
            for link in data.get("links", []):
                if link.get("rel") in ("approve", "payer-action"):
                    approve_url = link.get("href")
                    break
            return PayPalOrderCreated(
                order_id=order_id,
                status=data.get("status", "CREATED"),
                approval_url=approve_url,
                raw_summary={
                    "id": order_id,
                    "status": data.get("status"),
                    "links_count": len(data.get("links", [])),
                },
            )
        except httpx.TimeoutException as exc:
            raise PayPalTimeoutError(f"PayPal create order timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise PayPalError(f"PayPal create order network error: {exc}") from exc

    def get_order_and_verify(
        self,
        *,
        order_id: str,
        expected_amount_minor_units: int,
        expected_currency: str,
        expected_checkout_id: str | None = None,
        expected_intent_id: str | None = None,
        expected_intent_version: int | None = None,
        expected_cart_items: list[dict[str, Any]] | None = None,
    ) -> PayPalOrderVerified:
        token = self.get_access_token()
        try:
            with self._http_client() as client:
                resp = client.get(
                    f"/v2/checkout/orders/{order_id}",
                    headers={"Authorization": f"Bearer {token}"},
                )
            if resp.status_code >= 400:
                raise PayPalError(
                    f"PayPal get order failed (HTTP {resp.status_code}): {resp.text[:300]}"
                )
            data = resp.json()
        except httpx.TimeoutException as exc:
            raise PayPalTimeoutError(f"PayPal order lookup timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise PayPalError(f"PayPal order lookup network error: {exc}") from exc

        returned_id = data.get("id")
        if returned_id != order_id:
            raise PayPalVerificationError(
                f"PayPal order ID mismatch (expected {order_id}, got {returned_id})."
            )

        units = data.get("purchase_units") or []
        if not units:
            raise PayPalVerificationError("PayPal order missing purchase_units.")

        unit = units[0]
        if expected_checkout_id and unit.get("reference_id") is not None:
            if unit.get("reference_id") != expected_checkout_id:
                raise PayPalVerificationError(
                    f"PayPal purchase_unit reference_id mismatch (expected {expected_checkout_id}, got {unit.get('reference_id')})."
                )

        if expected_intent_id and expected_intent_version is not None and unit.get("custom_id") is not None:
            expected_custom = f"{expected_intent_id}:v{expected_intent_version}"
            if unit.get("custom_id") != expected_custom:
                raise PayPalVerificationError(
                    f"PayPal purchase_unit custom_id mismatch (expected {expected_custom}, got {unit.get('custom_id')})."
                )

        amount_obj = unit.get("amount") or {}
        returned_currency = str(amount_obj.get("currency_code", "")).upper()
        returned_value = str(amount_obj.get("value", ""))
        if returned_currency != expected_currency.upper():
            raise PayPalVerificationError(
                f"PayPal order currency mismatch (expected {expected_currency}, got {returned_currency})."
            )

        try:
            returned_minor = decimal_str_to_minor_units(returned_value, returned_currency)
        except Exception as exc:
            raise PayPalVerificationError(f"Invalid PayPal order amount '{returned_value}': {exc}") from exc

        if returned_minor != int(expected_amount_minor_units):
            raise PayPalVerificationError(
                f"PayPal order amount mismatch (expected {expected_amount_minor_units}, got {returned_minor})."
            )

        # Verify line items whenever PayPal returns items in purchase_units
        returned_items = unit.get("items")
        if expected_cart_items and returned_items is not None:
            if len(returned_items) != len(expected_cart_items):
                raise PayPalVerificationError(
                    f"PayPal order item count mismatch (expected {len(expected_cart_items)}, got {len(returned_items)})."
                )
            for exp_item, ret_item in zip(expected_cart_items, returned_items):
                ret_sku = str(ret_item.get("sku") or "")
                exp_sku = str(exp_item.get("sku") or "")
                if ret_sku != exp_sku:
                    raise PayPalVerificationError(
                        f"PayPal item SKU mismatch (expected {exp_sku}, got {ret_sku})."
                    )
                try:
                    ret_qty = int(ret_item.get("quantity", 0))
                except (TypeError, ValueError) as exc:
                    raise PayPalVerificationError(f"Invalid PayPal item quantity: {exc}") from exc
                if ret_qty != int(exp_item.get("quantity", 0)):
                    raise PayPalVerificationError(
                        f"PayPal item quantity mismatch for {exp_sku} (expected {exp_item.get('quantity')}, got {ret_qty})."
                    )
                unit_amt = ret_item.get("unit_amount") or {}
                if str(unit_amt.get("currency_code", "")).upper() != expected_currency.upper():
                    raise PayPalVerificationError(f"PayPal item currency mismatch for {exp_sku}.")
                ret_unit_minor = decimal_str_to_minor_units(
                    str(unit_amt.get("value", "0")), expected_currency
                )
                if ret_unit_minor != int(exp_item.get("unit_price_minor_units", -1)):
                    raise PayPalVerificationError(
                        f"PayPal item unit price mismatch for {exp_sku} (expected {exp_item.get('unit_price_minor_units')}, got {ret_unit_minor})."
                    )

        payer = data.get("payer") or {}
        payer_email = payer.get("email_address")
        captures = ((unit.get("payments") or {}).get("captures") or [])
        capture_id = captures[0].get("id") if captures else None

        return PayPalOrderVerified(
            order_id=returned_id,
            status=str(data.get("status", "UNKNOWN")),
            amount_minor_units=returned_minor,
            currency=returned_currency,
            payer_email=payer_email,
            capture_id=capture_id,
            raw_summary={
                "id": returned_id,
                "status": data.get("status"),
                "reference_id": unit.get("reference_id"),
                "custom_id": unit.get("custom_id"),
                "items_verified": returned_items is not None,
                "amount_value": returned_value,
                "currency_code": returned_currency,
                "capture_id": capture_id,
            },
        )

    def capture_order(
        self,
        *,
        order_id: str,
        capture_idempotency_key: str,
        expected_currency: str,
    ) -> PayPalCaptureResult:
        token = self.get_access_token()
        try:
            with self._http_client() as client:
                resp = client.post(
                    f"/v2/checkout/orders/{order_id}/capture",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                        "PayPal-Request-Id": capture_idempotency_key,
                    },
                    json={},
                )
            if resp.status_code >= 400:
                raise PayPalError(
                    f"PayPal capture failed (HTTP {resp.status_code}): {resp.text[:400]}"
                )
            data = resp.json()
        except httpx.TimeoutException as exc:
            raise PayPalTimeoutError(f"PayPal capture timed out: {exc}") from exc
        except httpx.HTTPError as exc:
            raise PayPalError(f"PayPal capture network error: {exc}") from exc

        units = data.get("purchase_units") or []
        captures = ((units[0].get("payments") or {}).get("captures") or []) if units else []
        if not captures:
            raise PayPalVerificationError("PayPal capture response contained no capture record.")

        cap = captures[0]
        cap_status = str(cap.get("status", data.get("status", "UNKNOWN"))).upper()
        if cap_status not in {"COMPLETED", "PENDING"}:
            raise PayPalVerificationError(
                f"PayPal capture did not succeed (status={cap_status})."
            )
        cap_amount = cap.get("amount") or {}
        cap_currency = str(cap_amount.get("currency_code", expected_currency)).upper()
        cap_minor = decimal_str_to_minor_units(str(cap_amount.get("value", "0.00")), cap_currency)
        payer_email = (data.get("payer") or {}).get("email_address")

        return PayPalCaptureResult(
            order_id=str(data.get("id", order_id)),
            capture_id=str(cap.get("id")),
            status=cap_status,
            amount_minor_units=cap_minor,
            currency=cap_currency,
            payer_email=payer_email,
            raw_summary={
                "order_id": data.get("id", order_id),
                "order_status": data.get("status"),
                "capture_id": cap.get("id"),
                "capture_status": cap.get("status"),
                "amount": cap_amount,
            },
        )

    def verify_webhook_signature(
        self,
        *,
        headers: dict[str, str],
        webhook_event: dict[str, Any],
    ) -> bool:
        """Verify PayPal webhook authenticity via PayPal's official verify-webhook-signature API."""
        webhook_id = self.settings.paypal_webhook_id.strip()
        if not webhook_id:
            return False

        normalized = {k.lower(): v for k, v in headers.items()}
        required_keys = [
            "paypal-auth-algo",
            "paypal-cert-url",
            "paypal-transmission-id",
            "paypal-transmission-sig",
            "paypal-transmission-time",
        ]
        if any(not normalized.get(k) for k in required_keys):
            return False

        token = self.get_access_token()
        payload = {
            "auth_algo": normalized["paypal-auth-algo"],
            "cert_url": normalized["paypal-cert-url"],
            "transmission_id": normalized["paypal-transmission-id"],
            "transmission_sig": normalized["paypal-transmission-sig"],
            "transmission_time": normalized["paypal-transmission-time"],
            "webhook_id": webhook_id,
            "webhook_event": webhook_event,
        }
        try:
            with self._http_client() as client:
                resp = client.post(
                    "/v1/notifications/verify-webhook-signature",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            if resp.status_code >= 400:
                return False
            result = resp.json()
            return str(result.get("verification_status", "")).upper() == "SUCCESS"
        except Exception:
            return False
