# Threat Model

## Assets Protected

1. **Customer Financial Funds / PayPal Sandbox Checkout Authorization**
2. **Customer-Approved Policy Snapshots (`PurchaseIntent` & `IntentApproval`)**
3. **Authoritative Cart & Fee Calculations**
4. **PayPal Client Secrets & HMAC Signing Secret**
5. **Audit Trail Integrity (`AuditEvent`)**

## Trust Boundaries

| Boundary | Trusted Actor | Untrusted Input | Enforcement Mechanism |
|---|---|---|---|
| **Customer Policy Boundary** | Authenticated / Session Customer | LLM Intent Parser, Merchant Pages, Shopping Agent | Drafts never auto-approve; edits increment `version` and require explicit confirmation + HMAC-SHA256 |
| **Agent Tool Boundary** | Server Catalog & Checkout APIs | Product Descriptions, Untrusted Promo Text, LLM Tool Arguments | Narrow 5-tool allowlist, Pydantic validation, zero payment/approval privileges |
| **Payment Gate Boundary** | IntentGuard Server Engine | Proposed Cart, Client Checkout Requests | Deterministic checks at `PRE_ORDER` and `PRE_CAPTURE`; client totals ignored |
| **PayPal Boundary** | PayPal Sandbox API v2 | Browser Return Redirects, Webhook Payloads | Direct server `GET /v2/checkout/orders/{id}` verification + PayPal webhook signature API |

## Threats & Mitigations

- **Indirect Prompt Injection**: Malicious instructions in synthetic product descriptions hijack the shopping agent. *Mitigation*: IntentGuard enforces customer-approved SKU, merchant, quantity, and budget deterministically without consulting the agent.
- **Hidden Checkout Surcharges**: Checkout endpoints append extra handling fees (`$90 -> $115`). *Mitigation*: IntentGuard recomputes integer minor-unit totals and blocks any unapproved fee (`UNAUTHORIZED_FEE`) even when total remains under the ceiling.
- **Same-Price SKU Swap & Seller Substitution**: Attacker substitutes a cheaper or identically priced SKU (`$90 -> $90`) or unverified reseller (`$89`). *Mitigation*: Explicit `product_id`, `sku`, and `merchant_id` equality checks.
- **TOCTOU (Time-of-Check to Time-of-Use)**: Cart or policy changes between initial check and PayPal capture. *Mitigation*: `CheckoutSession` stores a canonical `cart_snapshot_json`; `PRE_CAPTURE` re-runs IntentGuard against the latest intent version and snapshot.
- **Duplicate Capture & Timeout Replay**: Network timeout or double-click attempts duplicate capture. *Mitigation*: Distinct `PayPal-Request-Id` idempotency keys, per-checkout thread lock, terminal `PAYMENT_COMPLETED` state check, and `PAYMENT_STATUS_UNKNOWN` reconciliation.
- **SSRF in Attack Generator**: AI-generated payloads contain external URLs. *Mitigation*: `_sanitize_untrusted_text` strips HTTP/HTTPS URLs and executes scenarios exclusively against local DB fixtures.
- **Cross-Session Tampering**: Another session attempts to approve or mutate a customer's intent. *Mitigation*: `X-Session-Id` ownership enforcement (`403 SESSION_FORBIDDEN`).
