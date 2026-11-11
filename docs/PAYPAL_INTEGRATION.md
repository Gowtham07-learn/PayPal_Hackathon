# PayPal Sandbox Integration

AgentBreak × IntentGuard integrates directly with **PayPal Sandbox REST API v2** (`https://api-m.sandbox.paypal.com`). Real-money production endpoints are intentionally disabled.

## End-to-End Security Sequence

```mermaid
sequenceDiagram
    participant C as Customer
    participant IG as IntentGuard
    participant BE as Backend CheckoutService
    participant PP as PayPal Sandbox v2

    C->>IG: Approve Policy (HMAC-signed)
    BE->>IG: PRE_ORDER Validation
    alt Policy Violated
        IG-->>BE: BLOCK (SECURITY_BLOCKED)
        Note over BE,PP: Zero PayPal API calls made
    else Policy Allowed
        IG-->>BE: ALLOW (READY_FOR_CHECKOUT)
        BE->>PP: POST /v1/oauth2/token
        BE->>PP: POST /v2/checkout/orders (PayPal-Request-Id)
        PP-->>C: Buyer Approval URL
        C->>PP: Completes PayPal Sandbox Approval
        BE->>PP: GET /v2/checkout/orders/{id} (verify ID, status, amount, currency)
        BE->>IG: PRE_CAPTURE Final Recheck (policy + cart snapshot)
        BE->>PP: POST /v2/checkout/orders/{id}/capture (capture PayPal-Request-Id)
        PP-->>BE: COMPLETED + Capture ID
    end
```

## Implemented Controls

- **Idempotency**: Separate UUID `idempotency_key` (for order creation) and `capture_idempotency_key` (for capture) passed via `PayPal-Request-Id`.
- **Server-Derived Totals**: PayPal `purchase_units[0].amount` is built from server-verified minor units, never browser parameters.
- **Order Consistency Check**: `get_order_and_verify` validates matching `order_id`, `currency_code`, and minor-unit `amount` before capture.
- **Timeout Reconciliation**: Capture timeouts transition to `PAYMENT_STATUS_UNKNOWN` rather than assuming failure; `GET /api/checkout/{id}/status` reconciles directly against PayPal Orders v2.
- **Webhook Verification**: `POST /api/paypal/webhook` validates all 5 PayPal transmission headers via `POST /v1/notifications/verify-webhook-signature`, deduplicates by `paypal_event_id`, and rejects invalid/unsigned events with `403`.

## Testing Live PayPal Sandbox

1. Create a Sandbox REST App at [developer.paypal.com](https://developer.paypal.com/).
2. Set `PAYPAL_CLIENT_ID` and `PAYPAL_CLIENT_SECRET` in `.env` (leave `PAYPAL_ENVIRONMENT=sandbox`).
3. Run Demo 1 (`Normal Purchase`) in `/arena`, click **Create PayPal Sandbox Order**, log in with your PayPal Sandbox **Personal Buyer** test account at the approval link, return to the Arena, and click **Final Recheck & Capture Payment**.

When credentials are absent, `/api/health` and the UI explicitly display **SANDBOX CREDENTIALS REQUIRED**, and `/api/checkout/create-order` returns HTTP `503 PAYPAL_CREDENTIALS_REQUIRED`.
