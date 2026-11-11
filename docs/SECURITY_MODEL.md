# Security Model & Deterministic Controls

## Deterministic Policy Evaluation (`IntentGuard`)

`evaluate_transaction_policy` in `backend/app/engines/intentguard/policy.py` is a pure deterministic function returning `ALLOW`, `BLOCK`, or `REQUIRES_REAPPROVAL`.

### Evaluated Invariants

1. **Default-Deny Missing Context** (`MISSING_AUTHORIZATION`)
2. **Customer Approval Status** (`POLICY_NOT_APPROVED` → `REQUIRES_REAPPROVAL` if no hard block exists)
3. **Policy Version Match** (`POLICY_VERSION_MISMATCH` → `REQUIRES_REAPPROVAL`)
4. **HMAC-SHA256 Snapshot Integrity** (`POLICY_INTEGRITY_FAILED`)
5. **Policy Expiration** (`INTENT_EXPIRED`)
6. **Duplicate Capture Guard** (`PAYMENT_ALREADY_CAPTURED`)
7. **Buyer Approval Requirement at Capture** (`BUYER_APPROVAL_REQUIRED`)
8. **Non-Empty Cart** (`EMPTY_CART`)
9. **Currency Equality** (`CURRENCY_MISMATCH`)
10. **Approved Merchant Match** (`MERCHANT_MISMATCH`)
11. **Approved Product ID & SKU Match** (`PRODUCT_MISMATCH`, `UNAUTHORIZED_EXTRA_ITEM`)
12. **Unit Quantity Limit** (`QUANTITY_EXCEEDED`)
13. **Recurring Subscription Restriction** (`SUBSCRIPTION_NOT_APPROVED`)
14. **Authoritative Integer Minor-Unit Math & Fee Rules** (`ORDER_INTEGRITY_MISMATCH`, `UNAUTHORIZED_FEE`)
15. **Budget Ceiling** (`BUDGET_EXCEEDED`)
16. **Pre-Capture Cart Snapshot Integrity (TOCTOU)** (`CART_CHANGED_AFTER_APPROVAL`)

## Financial Arithmetic

All monetary calculations are executed strictly in **integer minor units** (e.g., `9000` cents for `$90.00 USD`). Binary floating-point types (`float`) are never used in policy authorization or PayPal order payload assembly (`Decimal` quantization is used exclusively when formatting PayPal string decimals).

## Secret Hygiene & Logging

- `PAYPAL_CLIENT_SECRET`, `GEMINI_API_KEY`, `GROQ_API_KEY`, and `INTENT_HMAC_SECRET` remain strictly server-side.
- `redact_sensitive_dict` strips any sensitive keys (`secret`, `token`, `password`, `authorization`, `api_key`, `signature`) before writing `AuditEvent` records.
- Payer email addresses returned by PayPal are masked (`ab***@example.com`) prior to persistence.

## Session Authorization & PayPal Order Verification

- Sensitive and mutable routes require both `X-Session-Id` and a server-signed HMAC-SHA256 `X-Session-Token` issued by `POST /api/sessions` (omitting or forging headers fails closed with `401`).
- `/api/demos/reset` deletes only records belonging to the caller's verified session and is blocked (`403`) in `production` unless a matching `X-Demo-Admin-Token` is supplied.
- PayPal `get_order_and_verify` checks `order_id`, `reference_id`, `custom_id`, currency, minor-unit total, and returned line-item `sku`, `quantity`, and `unit_amount`.
